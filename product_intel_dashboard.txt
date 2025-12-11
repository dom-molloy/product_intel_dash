import streamlit as st
from snowflake.snowpark.context import get_active_session
import pandas as pd

# Connect to Snowflake and load data
session = get_active_session()
df = session.table('reviews_with_sentiment').to_pandas()

# App title
st.title("Product Intelligence Dashboard")

# -------------------------------------------------------------------
# CARD-STYLE PRODUCT SELECTOR
# -------------------------------------------------------------------

products = sorted(df["PRODUCT"].unique())

# Initialize selection in session_state (default: all products)
if "selected_products" not in st.session_state:
    st.session_state["selected_products"] = products.copy()

selected_products = st.session_state["selected_products"]

# Simple CSS to make buttons look like cards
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

# Show products as cards in a grid
num_cols = 3
cols = st.columns(num_cols)

for idx, product in enumerate(products):
    col = cols[idx % num_cols]
    is_selected = product in selected_products

    # Choose CSS class based on selection
    css_class = "product-card-selected" if is_selected else "product-card"
    label = f"✅ {product}" if is_selected else product

    with col:
        # Wrap the button in a div so CSS can target it
        container = st.container()
        container.markdown(f"<div class='{css_class}'>", unsafe_allow_html=True)
        if container.button(label, key=f"product_{product}"):
            # Toggle selection
            if is_selected:
                st.session_state["selected_products"] = [
                    p for p in selected_products if p != product
                ]
            else:
                st.session_state["selected_products"] = selected_products + [product]
            # Force local variable to sync with session_state
            selected_products = st.session_state["selected_products"]
        container.markdown("</div>", unsafe_allow_html=True)

# Apply product filter to entire dataset
filtered_df = df[df["PRODUCT"].isin(selected_products)] if selected_products else df.iloc[0:0]

# Display current filter
if len(selected_products) == 0:
    st.warning("⚠️ No products selected — results will be empty.")
elif len(selected_products) == 1:
    st.markdown(f"### 🔍 Filtering on **{selected_products[0]}**")
else:
    formatted = ", ".join([f"**{p}**" for p in selected_products])
    st.markdown(f"### 🔍 Filtering on products: {formatted}")

# -------------------------------------------------------------------
# PRODUCT INTELLIGENCE SECTION
# -------------------------------------------------------------------

st.header("Product Intelligence")

if len(selected_products) == 1:
    st.markdown(f"**Product Selected:** `{selected_products[0]}`")
elif len(selected_products) > 1:
    st.markdown(
        "**Products Selected:** "
        + ", ".join([f"`{p}`" for p in selected_products])
    )
else:
    st.markdown("**No products selected**")


# ---- DATA PREVIEW ----
st.subheader("Data Preview (Filtered)")
st.dataframe(filtered_df.head())


# ---- AVERAGE SENTIMENT BY REGION ----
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


# ---- DELIVERY ISSUES ----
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


# ---- CHATBOT (Cortex SQL Version) ----
st.subheader("Ask Questions About Your Filtered Data")

user_question = st.text_input("Enter your question here:")

if user_question:
    # Convert filtered data to string context
    df_string = filtered_df.to_string(index=False).replace("'", "''")

    prompt = (
        "Answer this question using the filtered dataset "
        "(only selected products): "
        f"{user_question} <context>{df_string}</context>"
    )

    safe_prompt = prompt.replace("'", "''")

    result_df = session.sql(f"""
        SELECT snowflake.cortex.complete(
            'claude-3-5-sonnet',
            '{safe_prompt}'
        ) AS RESPONSE
    """).to_pandas()

    answer = result_df["RESPONSE"][0]
    st.write(answer)