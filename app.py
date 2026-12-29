import random
import time
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Smart UPI Checkout & Failure Recovery Simulator", layout="wide")
st.title("💳 Smart UPI Checkout & Failure Recovery Simulator")
st.caption("Fintech PM Case Study: Reducing payment gateway drop-offs using real-time bank health routing & 1-click UPI Lite / VPA fallbacks.")

# --- SIDEBAR: CHAOS & NETWORK SIMULATOR ---
with st.sidebar:
    st.header("1. Gateway Chaos Simulator")
    st.caption("Simulate real-world Indian UPI infrastructure outages:")
    
    bank_status = st.selectbox(
        "Remitter Bank Health (e.g., SBI / HDFC)",
        [
            "Healthy (98% Success Rate)",
            "Degraded — SBI Server Latency (62% Success)",
            "Outage — SBI Remitter Timeout U30 (28% Success)",
            "NPCI Throttling Spike — Error 91 (45% Success)"
        ],
        index=2
    )
    
    order_amount = st.number_input("Cart Order Amount (₹)", min_value=50, max_value=100000, value=850, step=50)
    upi_lite_balance = st.number_input("User's UPI Lite Wallet Balance (₹)", min_value=0, max_value=2000, value=1200, step=100)
    
    st.divider()
    st.header("2. PM Friction Guardrail")
    show_proactive_nudge = st.toggle("Enable Proactive Bank-Health Nudge", value=True)
    enable_smart_fallback = st.toggle("Enable 1-Click Smart Fallback on Failure", value=True)

# Determine failure probability from chaos setting
FAILURE_RATES = {
    "Healthy (98% Success Rate)": (0.02, "None", "Healthy"),
    "Degraded — SBI Server Latency (62% Success)": (0.38, "U30: Remitter Bank Response Delayed", "Degraded"),
    "Outage — SBI Remitter Timeout U30 (28% Success)": (0.72, "U30: SBI Core Banking Server Timeout", "Critical Outage"),
    "NPCI Throttling Spike — Error 91 (45% Success)": (0.55, "91: NPCI Switch Rate Limit Exceeded", "Degraded")
}
fail_prob, error_code, health_tag = FAILURE_RATES[bank_status]
upi_lite_eligible = (order_amount <= 1000) and (upi_lite_balance >= order_amount)

# --- TABS: INTERACTIVE CHECKOUT VS. 1,000-ORDER FUNNEL SIMULATION ---
tab1, tab2 = st.tabs(["📱 Interactive Checkout Experience (A/B)", "📊 1,000-Order Funnel & GMV Impact"])

with tab1:
    col_std, col_smart = st.columns(2)

    # LEFT: STANDARD DUMB CHECKOUT
    with col_std:
        st.subheader("Baseline: Standard UPI Checkout")
        st.info(f"**Payable Amount:** ₹{order_amount:,} | **Method:** `rahul.k@oksbi` (SBI)")
        
        if st.button("Pay ₹" + f"{order_amount:,}" + " (Standard Flow)", key="btn_std"):
            with st.spinner("Waiting for SBI server response..."):
                time.sleep(0.8)
            
            # Deterministic fail if outage > 50% for clear demo, else probabilistic
            failed = True if fail_prob >= 0.35 else (random.random() < fail_prob)
            if failed:
                st.error(f"❌ **Payment Failed ({error_code})**\n\nMoney was not deducted. Please try again later.")
                st.caption("📉 **UX Dead-End:** No fallback suggested. ~74% of users abandon the cart here.")
            else:
                st.success(f"✅ **Payment of ₹{order_amount:,} Successful!**")

    # RIGHT: SMART RECOVERY CHECKOUT
    with col_smart:
        st.subheader("Smart Checkout (Your Product)")
        
        # Proactive Nudge before user clicks Pay
        if health_tag != "Healthy" and show_proactive_nudge:
            if upi_lite_eligible:
                st.warning(
                    f"⚠️ **Low SBI Success Rate Detected ({int((1-fail_prob)*100)}%)**\n\n"
                    f"Recommended: Pay instantly via **UPI Lite** (PIN-less, bypasses bank server) — Balance: ₹{upi_lite_balance:,}"
                )
            else:
                st.warning(
                    f"⚠️ **High Failure Rate on `@oksbi` ({int((1-fail_prob)*100)}% success)**\n\n"
                    "Recommended: Switch to your secondary HDFC handle (`rahul.k@okhdfcbank`) for 98% success."
                )

        chosen_rail = st.radio(
            "Select Payment Rail",
            [
                f"⚡ UPI Lite (PIN-less Instant — ₹{upi_lite_balance:,} avail.)" if upi_lite_eligible else "⚡ UPI Lite (Ineligible: Amount > ₹1,000 or Low Balance)",
                "🏦 Primary VPA: rahul.k@oksbi (SBI)",
                "🏦 Secondary VPA: rahul.k@okhdfcbank (HDFC - 98% SR)"
            ],
            index=0 if (health_tag != "Healthy" and show_proactive_nudge and upi_lite_eligible) else 1
        )

        if st.button("Pay ₹" + f"{order_amount:,}" + " (Smart Flow)", type="primary", key="btn_smart"):
            with st.spinner("Smart routing transaction..."):
                time.sleep(0.6)
            
            if "UPI Lite" in chosen_rail and upi_lite_eligible:
                st.success(f"✅ **Paid ₹{order_amount:,} in 0.4s via UPI Lite!** (Bypassed SBI Server Outage)")
            elif "okhdfcbank" in chosen_rail:
                st.success(f"✅ **Paid ₹{order_amount:,} via Secondary HDFC VPA!** (98% Success Route)")
            else:
                # Primary SBI attempted
                failed = True if fail_prob >= 0.35 else (random.random() < fail_prob)
                if not failed:
                    st.success(f"✅ **Payment of ₹{order_amount:,} Successful!**")
                else:
                    st.error(f"❌ **SBI Server Timed Out ({error_code})**")
                    if enable_smart_fallback:
                        if upi_lite_eligible:
                            st.success(
                                f"💡 **Instant Recovery Option:** Complete this ₹{order_amount:,} payment in 1 tap using your **UPI Lite** wallet (No PIN required)!"
                            )
                            st.button(f"⚡ 1-Tap Retry with UPI Lite (₹{order_amount:,})", key="recover_lite")
                        else:
                            st.success(
                                "💡 **Instant Recovery Option:** SBI servers are down. Retry with your saved **HDFC VPA (`@okhdfcbank`)** (98% current success rate)."
                            )
                            st.button("🔄 1-Tap Retry via @okhdfcbank", key="recover_vpa")

with tab2:
    st.subheader("Simulated Conversion Funnel & GMV Impact (1,000 Checkout Attempts)")
    st.caption(f"Simulating 1,000 users attempting a ₹{order_amount:,} payment under `{bank_status}`.")

    # Funnel Math grounded in realistic Indian payment gateway benchmarks
    total_attempts = 1000
    
    # Standard Flow:
    std_initial_success = round(total_attempts * (1 - fail_prob))
    std_failures = total_attempts - std_initial_success
    # Only ~22% manually retry on a generic error screen, and retry faces same bank failure rate
    std_manual_retries = round(std_failures * 0.22)
    std_retry_success = round(std_manual_retries * (1 - fail_prob))
    std_total_success = std_initial_success + std_retry_success
    std_gmv = std_total_success * order_amount

    # Smart Recovery Flow:
    # 1. Proactive nudge shifts 45% of users away from failing bank BEFORE attempt if enabled
    proactive_shifted = round(total_attempts * 0.45) if (health_tag != "Healthy" and show_proactive_nudge) else 0
    remaining_primary = total_attempts - proactive_shifted
    
    smart_proactive_success = round(proactive_shifted * 0.98)
    smart_primary_success = round(remaining_primary * (1 - fail_prob))
    smart_primary_failures = remaining_primary - smart_primary_success
    
    # 2. Smart fallback recovers 58% of primary failures via 1-tap UPI Lite / secondary VPA
    smart_recovered = round(smart_primary_failures * 0.58 * 0.97) if enable_smart_fallback else 0
    smart_total_success = smart_proactive_success + smart_primary_success + smart_recovered
    smart_gmv = smart_total_success * order_amount

    recovered_orders = smart_total_success - std_total_success
    recovered_gmv = smart_gmv - std_gmv
    conv_lift = ((smart_total_success - std_total_success) / total_attempts) * 100

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Standard Checkout Conv.", f"{(std_total_success/10):.1f}%", f"{std_total_success} orders")
    c2.metric("Smart Checkout Conv.", f"{(smart_total_success/10):.1f}%", f"{conv_lift:+.1f}% lift")
    c3.metric("Recovered Orders", f"+{recovered_orders}", "Out of 1,000 attempts")
    c4.metric("Recovered GMV", f"₹{recovered_gmv:,}", f"At ₹{order_amount:,} AOV")

    funnel_df = pd.DataFrame({
        "Funnel Stage": [
            "1. Checkout Initiated",
            "2. Proactive Pre-Pay Reroute (Healthy Rail)",
            "3. Initial Attempt Succeeded",
            "4. Post-Failure Smart Recovery Succeeded",
            "5. Final Completed Orders"
        ],
        "Standard Checkout (Users)": [
            total_attempts,
            0,
            std_initial_success,
            std_retry_success,
            std_total_success
        ],
        "Smart Recovery Checkout (Users)": [
            total_attempts,
            proactive_shifted,
            smart_proactive_success + smart_primary_success,
            smart_recovered,
            smart_total_success
        ]
    })

    st.dataframe(funnel_df, use_container_width=True)

    st.markdown("### PM Trade-Off Analysis")
    st.markdown(
        "- **Friction vs. Conversion Trade-Off:** Showing a proactive bank-health warning adds 1 extra visual element before payment, which can create minor hesitation when a bank is only mildly degraded. However, during severe remitter outages (`U30`), proactive routing prevents hard failures and recovers **+"
        f"{conv_lift:.1f}%** conversion.\n"
        "- **Guardrail Metric:** Track **Checkout Time-to-Complete (seconds)** and **False-Alarm Nudge Rate** so proactive warnings only trigger when a bank's 5-minute rolling success rate drops below **75%**."
    )
