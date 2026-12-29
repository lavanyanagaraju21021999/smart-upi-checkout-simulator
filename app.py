import random
import time
import pandas as pd
import streamlit as st

st.set_page_config(page_title="In-App UPI Smart Routing & Failure Recovery Simulator", layout="wide")
st.title("💳 In-App UPI Smart Routing & Failure Recovery Simulator")
st.caption(
    "Fintech PM Case Study (UPI TPAP App Sheet): Reducing payment drop-offs during remitter bank outages "
    "using in-app bank health signals, UPI Lite, and linked backup bank accounts."
)

st.info(
    "📱 **Product Context & Scope:** Because merchant gateways cannot view a user's UPI Lite balance or secondary bank accounts, "
    "this feature is designed for the **UPI App payment sheet** (e.g., PhonePe, GPay, Paytm) where linked accounts and wallet state reside. "
    "All bank success rates, latencies, and funnel projections below are **simulated model assumptions**."
)

# --- SIDEBAR: CHAOS & NETWORK SIMULATOR ---
with st.sidebar:
    st.header("1. Bank & Network Chaos Simulator")
    st.caption("Simulate real-world Indian UPI infrastructure states:")

    bank_status = st.selectbox(
        "Primary Remitter Bank Health (SBI ••4821)",
        [
            "Healthy (98% Assumed Success)",
            "Degraded — SBI Server Latency (62% Assumed Success)",
            "Outage — SBI Remitter Timeout U30 (28% Assumed Success)",
            "NPCI Throttling Spike — Error 91 (45% Assumed Success)"
        ],
        index=2
    )

    order_amount = st.number_input("Payment Amount (₹)", min_value=50, max_value=100000, value=850, step=50)
    upi_lite_balance = st.number_input("On-Device UPI Lite Balance (₹)", min_value=0, max_value=2000, value=1200, step=100)

    st.divider()
    st.header("2. PM Friction Controls")
    show_proactive_nudge = st.toggle("Enable Proactive Bank-Health Nudge", value=True)
    enable_smart_fallback = st.toggle("Enable 1-Tap Smart Fallback on Failure", value=True)

FAILURE_RATES = {
    "Healthy (98% Assumed Success)": (0.02, "None", "Healthy"),
    "Degraded — SBI Server Latency (62% Assumed Success)": (0.38, "U30: Remitter Bank Response Delayed", "Degraded"),
    "Outage — SBI Remitter Timeout U30 (28% Assumed Success)": (0.72, "U30: SBI Core Banking Server Timeout", "Critical Outage"),
    "NPCI Throttling Spike — Error 91 (45% Assumed Success)": (0.55, "91: NPCI Switch Rate Limit Exceeded", "Degraded")
}

fail_prob, error_code, health_tag = FAILURE_RATES[bank_status]
primary_sr_pct = int(round((1 - fail_prob) * 100))

# UPI Lite rules: per-transaction cap is ₹1,000 AND balance must cover order_amount
upi_lite_eligible = (order_amount <= 1000) and (upi_lite_balance >= order_amount)
if order_amount > 1000:
    lite_ineligible_reason = "Disabled: Exceeds ₹1,000 per-transaction UPI Lite cap"
elif upi_lite_balance < order_amount:
    lite_ineligible_reason = f"Disabled: Insufficient UPI Lite balance (₹{upi_lite_balance:,} < ₹{order_amount:,})"
else:
    lite_ineligible_reason = ""

# Track post-failure states across reruns so 1-tap recovery buttons work interactively
if "std_failed" not in st.session_state:
    st.session_state.std_failed = False
if "smart_failed" not in st.session_state:
    st.session_state.smart_failed = False
if "smart_recovered_msg" not in st.session_state:
    st.session_state.smart_recovered_msg = ""

tab1, tab2 = st.tabs(["📱 In-App UPI Payment Sheet (A/B)", "📊 Estimated Funnel & GMV Impact (1,000 Attempts)"])

with tab1:
    col_std, col_smart = st.columns(2)

    # LEFT: STANDARD UPI APP FLOW (NO PROACTIVE NUDGE, NO SMART FALLBACK)
    with col_std:
        st.subheader("Baseline: Standard UPI App Flow")
        st.markdown(f"**Payable Amount:** ₹{order_amount:,} | **Default Account:** Linked SBI Savings (`••4821`)")

        if st.button(f"Pay ₹{order_amount:,} via SBI ••4821 (Standard)", key="btn_std"):
            st.session_state.std_failed = False
            with st.spinner("Waiting for SBI remitter bank response..."):
                time.sleep(0.7)

            failed = True if fail_prob >= 0.35 else (random.random() < fail_prob)
            if failed:
                st.session_state.std_failed = True
            else:
                st.success(f"✅ **Payment of ₹{order_amount:,} Successful!**")

        if st.session_state.std_failed:
            st.error(f"❌ **Payment Failed ({error_code})**\n\nYour money was not deducted. Please try again later.")
            st.caption("📉 **Baseline Dead-End:** User is dropped back to the merchant app with no linked-account or UPI Lite fallback.")

    # RIGHT: SMART ROUTING & RECOVERY IN-APP FLOW
    with col_smart:
        st.subheader("Smart Flow: In-App Routing & Recovery")

        # Proactive Nudge (only shown when bank is unhealthy AND nudge toggle is ON)
        if health_tag != "Healthy" and show_proactive_nudge:
            if upi_lite_eligible:
                st.warning(
                    f"⚠️ **Low SBI Success Rate ({primary_sr_pct}% Assumed)**\n\n"
                    f"Recommended: Pay PIN-less via **UPI Lite** (bypasses remitter bank server) — ₹{upi_lite_balance:,} available."
                )
            else:
                st.warning(
                    f"⚠️ **Low SBI Success Rate ({primary_sr_pct}% Assumed)**\n\n"
                    "Recommended: Switch to your **Linked HDFC Savings (`••9104`)** (~98% assumed success)."
                )

        # Build rail options dynamically based on UPI Lite eligibility
        rail_options = []
        if upi_lite_eligible:
            rail_options.append(f"⚡ UPI Lite Wallet (PIN-less — ₹{upi_lite_balance:,} avail.)")
        rail_options.append(f"🏦 Linked SBI Savings ••4821 ({primary_sr_pct}% assumed SR)")
        rail_options.append("🏦 Linked HDFC Savings ••9104 (98% assumed SR)")

        if not upi_lite_eligible:
            st.caption(f"ℹ️ *UPI Lite unavailable — {lite_ineligible_reason}.*")

        # Default selection: if unhealthy + nudge ON, pre-select healthiest rail; otherwise keep default SBI
        if health_tag != "Healthy" and show_proactive_nudge:
            default_idx = 0 if upi_lite_eligible else 1
        else:
            default_idx = 1 if upi_lite_eligible else 0

        chosen_rail = st.radio("Select Linked Payment Account", rail_options, index=default_idx)

        if st.button(f"Pay ₹{order_amount:,} (Smart Flow)", type="primary", key="btn_smart"):
            st.session_state.smart_failed = False
            st.session_state.smart_recovered_msg = ""
            with st.spinner("Processing payment inside UPI app..."):
                time.sleep(0.5)

            if "UPI Lite" in chosen_rail:
                st.success(f"✅ **Paid ₹{order_amount:,} via UPI Lite (Simulated ~0.4s)!** Bypassed SBI remitter outage.")
            elif "HDFC" in chosen_rail:
                st.success(f"✅ **Paid ₹{order_amount:,} via Linked HDFC Savings ••9104!** (98% assumed success route)")
            else:
                failed = True if fail_prob >= 0.35 else (random.random() < fail_prob)
                if not failed:
                    st.success(f"✅ **Paid ₹{order_amount:,} via Linked SBI Savings ••4821!**")
                else:
                    st.session_state.smart_failed = True

        # Post-Failure Smart Recovery Card + Interactive 1-Tap Retry
        if st.session_state.smart_failed:
            st.error(f"❌ **SBI Remitter Bank Timed Out ({error_code})**")
            if enable_smart_fallback:
                if upi_lite_eligible:
                    st.info(
                        f"💡 **1-Tap Smart Recovery:** Complete this ₹{order_amount:,} payment instantly using your "
                        f"on-device **UPI Lite** balance (No PIN or SBI bank server needed)."
                    )
                    if st.button(f"⚡ 1-Tap Pay ₹{order_amount:,} with UPI Lite", key="btn_recover_lite"):
                        st.session_state.smart_failed = False
                        st.session_state.smart_recovered_msg = (
                            f"✅ **Recovered! Paid ₹{order_amount:,} via UPI Lite (Simulated ~0.4s)** after SBI timeout."
                        )
                        st.rerun()
                else:
                    st.info(
                        "💡 **1-Tap Smart Recovery:** SBI servers are experiencing an outage. "
                        "Switch to your **Linked HDFC Savings (`••9104`)** (~98% assumed success)."
                    )
                    if st.button(f"🔄 1-Tap Retry ₹{order_amount:,} via HDFC ••9104", key="btn_recover_hdfc"):
                        st.session_state.smart_failed = False
                        st.session_state.smart_recovered_msg = (
                            f"✅ **Recovered! Paid ₹{order_amount:,} via Linked HDFC Savings ••9104** after SBI timeout."
                        )
                        st.rerun()

        if st.session_state.smart_recovered_msg:
            st.success(st.session_state.smart_recovered_msg)

with tab2:
    st.subheader("Estimated Conversion & GMV Impact (Simulated 1,000 Attempts)")
    st.warning(
        "⚠️ **Simulated Model Estimate:** All figures below are illustrative projections based on the adjustable assumptions "
        "in the expanders below—not live production revenue."
    )

    with st.expander("⚙️ Adjust Simulation Model Assumptions", expanded=True):
        a1, a2, a3 = st.columns(3)
        manual_retry_pct = a1.slider("Baseline Manual Retry Rate (%)", 5, 50, 22, 1) / 100.0
        proactive_shift_pct = a2.slider("Smart Nudge Pre-Pay Shift (%)", 10, 80, 45, 5) / 100.0
        fallback_uptake_pct = a3.slider("Post-Failure 1-Tap Fallback Uptake (%)", 10, 85, 58, 2) / 100.0

    total_attempts = 1000
    backup_rail_sr = 0.98

    # Baseline Standard Flow
    std_initial_success = round(total_attempts * (1 - fail_prob))
    std_failures = total_attempts - std_initial_success
    std_manual_retries = round(std_failures * manual_retry_pct)
    std_retry_success = round(std_manual_retries * (1 - fail_prob))
