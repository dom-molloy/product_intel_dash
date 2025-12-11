import streamlit as st
import pandas as pd
import snowflake.connector

# -----------------------------------------------------------
# CONNECT TO SNOWFLAKE (using Streamlit secrets)
# -----------------------------------------------------------

@st.cache_resource
def get_connection():
    return snowflake.connector.connect(
        user=st.secrets["snowflake"]["user"],
        password=st.secrets["snowflake"]["password"],
        account=st.secrets["snowflake"]["account"],
        warehouse=st.secrets["snowflake"]["warehouse"],
        database=st.secrets["snowflake"]["database"],
        schema=st.secrets["snowflake"]["schema"],
    )

@st.cache_data
def load_data():
    conn = get_connection()
    query = "SELECT * FROM reviews_with_sentiment"
    df = pd.read_sql(query, conn)
    return df

df = load_data()

# -----------------------------------------------------------
# UI START – TITLE
# -----------------------------------------------------------

st.title("Product Intelligence Dashboard")

# -----------------------------------------------------------
# CARD-STYLE PRODUCT SELECTOR
# -----------------------------------------------------------

products = sorted(df["PRODUCT"].unique())

if "selected_products" not in st.session_state:
    st.session_state["selected_products"] = products.copy()

selected_products = st.session_state["selected_products"]

# CSS for card-style buttons
st.markdown(
    """
    <style>
    div.product-card > button {
        border-radius: 12px;
        border: 1px solid #4a90e2;
        padding: 0.6rem 0.8rem;
        margin-bottom: 0.5rem;
        width: 100%;
        background-color: #f0f6ff;
        color: #1f2933;
        font-weight: 600;
        text-align: left;
    }
    div.product-card-selected > button {
        border-radius: 12px;
        border: 2px solid #2563eb;
        padding: 0.6rem 0.8rem;
        margin-bottom: 0.5rem;
        width: 100%;
        background-color: #dbeafe;
        color: #111827;
        font-weight: 700;
        text-align: left;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.subheader("Select Products")

col_actions1, col_actions2 = st.columns([1, 1])
with col_actions1:
    if st.button("✅ Select all"):
        st.session_state["selected_products"] = products.copy()
        selected_products = st.session_state["selected_products"]
with col_actions2:
    if st.button("🧹 Clear all"):
        st.session_state["selected_products"] = []
        selected_products = st.session_state["selected_products"]

num_cols = 3
cols = st.columns(num_cols)

for idx, product in enumerate(products):
    col = cols[idx % num_cols]
    is_selected = product in selected_products
    css_class = "product-card-selected" if is_selected else "product-card"
    label = f"✅ {product}" if is_selected else product

    with col:
        container = st.container()
        container.markdown(f"<div class='{css_class}'>", unsafe_allow_html=True)
        if container.button(label, key=f"product_{product}"):
            if is_selected:
                st.session_state["selected_products"] = [
                    p for p in selected_products if p != product
                ]
            else:
                st.session_state["selected_products"] = selected_products + [product]
            selected_products = st.session_state["selected_products"]
        container.markdown("</div>", unsafe_allow_html=True)

# Filter data
filtered_df = (
    df[df["PRODUCT"].isin(selected_products)] if selected_products else df.iloc[0:0]
)

# Show current filter
if len(selected_products) == 0:
    st.warning("⚠️ No products selected — results will be empty.")
elif len(selected_products) == 1:
    st.markdown(f"### 🔍 Filtering on **{selected_products[0]}**")
else:
    formatted = ", ".join([f"**{p}**" for p in selected_products])
    st.markdown(f"### 🔍 Filtering on products: {formatted}")

# -----------------------------------------------------------
# PRODUCT INTELLIGENCE
# -----------------------------------------------------------

st.header("Product Intelligence")

if len(selected_products) == 1:
    st.markdown(f"**Product Selected:** `{selected_products[0]}`")
elif len(selected_products) > 1:
    st.markdown(
        "**Products Selected:** " +
        ", ".join([f"`{p}`" for p in selected_products])
    )
else:
    st.markdown("**No products selected**")

# Data preview
st.subheader("Data Preview (Filtered)")
st.dataframe(filtered_df.head())

# Average Sentiment by Region
st.subheader("Average Sentiment by Region")

if not filtered_df.empty:
    region_sentiment = (
        filtered_df
        .groupby("REGION")["SENTIMENT_SCORE"]
        .mean()
        .sort_values()
        .reset_index()
    )
    region_sentiment.columns = ["REGION", "AVERAGE_SENTIMENT"]

    st.bar_chart(
        data=region_sentiment,
        x="REGION",
        y="AVERAGE_SENTIMENT",
    )
else:
    st.info("No data to display for sentiment by region (no products selected).")

# Delivery issues
st.subheader("Delivery Issues by Region and Product")

if not filtered_df.empty:
    grouped_issues = (
        filtered_df
        .groupby(["REGION", "PRODUCT"])[["STATUS", "SENTIMENT_SCORE"]]
        .first()
        .reset_index()
    )
    st.dataframe(grouped_issues)
else:
    st.info("No delivery issues to display (no products selected).")

# -----------------------------------------------------------
# CHATBOT USING CORTEX VIA SQL (optional, requires Cortex)
# -----------------------------------------------------------

st.subheader("Ask Questions About Your Filtered Data")

user_question = st.text_input("Enter your question here:")

if user_question and not filtered_df.empty:
    df_string = filtered_df.to_string(index=False).replace("'", "''")
    prompt = (
        "Answer this question using the filtered dataset "
        "(only selected products): "
        f"{user_question} <context>{df_string}</context>"
    )
    safe_prompt = prompt.replace("'", "''")

    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(f"""
            SELECT snowflake.cortex.complete(
                'claude-3-5-sonnet',
                '{safe_prompt}'
            )
        """)
        answer = cur.fetchone()[0]
        st.write(answer)
    finally:
        cur.close()
elif user_question:
    st.info("Please select at least one product so I have data to answer from.")
