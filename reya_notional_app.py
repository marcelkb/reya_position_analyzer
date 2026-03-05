import re
import streamlit as st

st.set_page_config(page_title="Reya Notional Calc", layout="wide")
st.title("Reya Position Analyzer")

col_input, col_settings = st.columns([3, 1])

with col_input:
    raw_text = st.text_area(
        "Paste position text from Reya",
        height=400,
        placeholder="Paste the full positions table text here...",
    )

with col_settings:
    collateral = st.number_input("Collateral ($)", min_value=0.0, value=2100.0, step=100.0)
    calculate = st.button("Calculate", type="primary", use_container_width=True)

if not calculate:
    st.info("Paste your Reya positions text, set your collateral, then press Calculate.")
    st.stop()

if not raw_text.strip():
    st.warning("Please paste your positions text first.")
    st.stop()

# --- Parsing ---
blocks = re.split(r'\n--\n', raw_text)
positions = []

for block in blocks:
    symbol_match = re.search(r'\n([A-Z]{2,10})\n', block)
    if not symbol_match:
        continue

    symbol = symbol_match.group(1)

    value_match = re.search(r'\n(-?\$\d{1,3}(?:,\d{3})*(?:\.\d+)?)', block)
    if not value_match:
        continue

    value = float(value_match.group(1).replace('$', '').replace(',', ''))

    symbol_type = "ALT" if symbol not in ["BTC", "ETH"] else symbol

    positions.append({
        "symbol": symbol,
        "type": symbol_type,
        "value": value,
    })

if not positions:
    st.warning("No positions found. Make sure the text is pasted correctly.")
    st.stop()

# --- Calculations ---
position_values = [p["value"] for p in positions]
long_exposure = sum(v for v in position_values if v > 0)
short_exposure = sum(abs(v) for v in position_values if v < 0)
net_exposure = long_exposure - short_exposure
total_notional = long_exposure + short_exposure

leverage = total_notional / collateral if collateral else 0
leverage_net = net_exposure / collateral if collateral else 0
delta_bias_pct = (net_exposure / total_notional * 100) if total_notional else 0

if delta_bias_pct > 50:
    bias_label = "Highly Net Long 🚀"
elif 20 < delta_bias_pct <= 50:
    bias_label = "Net Long 📈"
elif 5 < delta_bias_pct <= 20:
    bias_label = "Slightly Net Long ↗"
elif -5 <= delta_bias_pct <= 5:
    bias_label = "Market Neutral ⚖"
elif -20 <= delta_bias_pct < -5:
    bias_label = "Slightly Net Short ↘"
elif -50 <= delta_bias_pct < -20:
    bias_label = "Net Short 📉"
else:
    bias_label = "Highly Net Short 🐻"

multipliers = {"BTC": 1.0, "ETH": 2.0, "ALT": 2.5}

def simulate_market_move(move_pct):
    total_pnl = 0.0
    for pos in positions:
        effective_move = move_pct * multipliers[pos["type"]]
        total_pnl += pos["value"] * effective_move
    return total_pnl

moves = [0.05, -0.05, 0.10, -0.10, 0.20, -0.20]
sim_results = {f"{int(m * 100):+d}%": simulate_market_move(m) for m in moves}

liq_buffer_pct = (collateral / total_notional * 100) if total_notional else 0
liq_buffer_opt_pct = (collateral / abs(net_exposure) * 100) if net_exposure else 0

# --- Output ---
st.divider()

results_col, table_col = st.columns([2, 1])

with results_col:
    st.code(
        f"--- EXPOSURE ---\n"
        f"Long Exposure:   ${long_exposure:>10,.2f}\n"
        f"Short Exposure:  ${short_exposure:>10,.2f}\n"
        f"Net Exposure:    ${net_exposure:>10,.2f}\n"
        f"\n"
        f"--- LEVERAGE ---\n"
        f"Total Notional:      ${total_notional:>10,.2f}\n"
        f"Collateral:          ${collateral:>10,.2f}\n"
        f"Effective Leverage:  {leverage:>10.2f}x\n"
        f"Net Leverage:        {leverage_net:>10.2f}x\n"
        f"\n"
        f"--- DELTA BIAS ---\n"
        f"Portfolio Delta Bias: {delta_bias_pct:.2f}% — {bias_label}\n"
        f"\n"
        f"--- LIQUIDATION BUFFER ---\n"
        f"Approx liq. move (net):        {liq_buffer_opt_pct:.2f}%\n"
        f"Approx liq. move (worst case): {liq_buffer_pct:.2f}%",
        language=None,
    )

    st.subheader("--- PNL SIMULATION ---")
    sim_cols = st.columns(len(sim_results))
    for col, (move_label, pnl) in zip(sim_cols, sim_results.items()):
        col.metric(
            f"Move {move_label}",
            f"${pnl:,.2f}",
            delta=f"{pnl / collateral * 100:+.1f}% of collateral" if collateral else "",
            delta_color="normal",
        )

with table_col:
    st.caption("Parsed Positions")
    st.table(
        [{"Symbol": p["symbol"], "Type": p["type"], "Side": "Long" if p["value"] > 0 else "Short", "Value": f"${p['value']:,.2f}"}
         for p in positions]
    )
