import random
import pandas as pd

random.seed(42)

TEMPLATES = {
    "Billing & Payments": {
        "High": [
            "My card was charged twice for the same order today and the amount is stuck pending.",
            "Unauthorized payment deducted from my account without any confirmation.",
            "Payment failed at checkout but money was debited from my bank account.",
            "Double billing happened on my subscription invoice and I need an urgent refund.",
            "Charged full annual fee instead of the discounted plan I selected.",
            "Fraudulent charge appeared on my billing statement an hour ago.",
            "Refund for cancelled order has not arrived after two weeks and balance shows wrong.",
            "Auto-renewal charged my expired card and locked my active account.",
            "Wrong tax amount billed on high-value invoice and payment gateway errored.",
            "Duplicate transaction posted twice for a single invoice payment.",
        ],
        "Medium": [
            "My invoice shows the wrong billing address and needs correction.",
            "Promo code did not apply at checkout even though it is still valid.",
            "GST details are missing from my recent payment receipt.",
            "Billing cycle date shifted unexpectedly after upgrading my plan.",
            "Payment receipt download button gives a blank page.",
            "Need a copy of last month's paid bill for expense reimbursement.",
            "Discount coupon expired while I was reviewing my cart.",
            "Statement shows pending status for a card payment made yesterday.",
        ],
        "Low": [
            "Where can I view older billing statements from last year?",
            "Please update my saved billing email address for future receipts.",
            "Can I switch my monthly billing reminder to a different day?",
            "Love how clean the billing portal is, just checking how invoice emails are formatted.",
            "Question about how currency conversion is shown on invoices.",
            "Great service overall, would like to know if a card nickname can be added.",
        ],
    },
    "Account & Security": {
        "High": [
            "Someone logged into my account from an unknown device and changed my email.",
            "My account was hacked and I am locked out of my profile.",
            "Suspicious password reset alerts keep arriving and my account looks compromised.",
            "Two-factor authentication was disabled without my permission.",
            "Attackers are attempting repeated logins on my account right now.",
            "My account credentials may have been leaked and active sessions look hijacked.",
            "Cannot access my account due to a security lock during an active transaction.",
            "Unauthorized profile changes were made while I was offline.",
        ],
        "Medium": [
            "Password reset email is not arriving in my inbox or spam folder.",
            "Two-factor verification code keeps showing invalid on my phone.",
            "Logged out unexpectedly and backup codes are not working.",
            "Account verification link expired before I could open it.",
            "Authenticator app time sync issue is blocking sign-in.",
            "Security question reset option is not showing on the login page.",
        ],
        "Low": [
            "How do I change my display name and profile photo?",
            "Where do I review active login sessions in account settings?",
            "Can I set a custom avatar for my user profile?",
            "Asking how to update my phone number in profile preferences.",
            "How do I download a copy of my basic account details?",
            "Really appreciate the new security layout, suggestion to add a dark mode toggle.",
        ],
    },
    "Technical Issue": {
        "High": [
            "The website is completely down and customers cannot place orders.",
            "Critical server error 500 is crashing the checkout page for everyone.",
            "Application freezes and crashes every time I try to save my work.",
            "Data loss occurred after the app crashed mid-update.",
            "Service outage is blocking access to the main dashboard right now.",
            "API requests are timing out completely and breaking live workflows.",
            "App crashes immediately on launch after the latest update.",
            "Database timeout error is stopping all submissions.",
        ],
        "Medium": [
            "The page loads very slowly and search filters sometimes hang.",
            "Exporting CSV reports fails intermittently on larger lists.",
            "Notifications are delayed by several hours in the web app.",
            "Uploaded attachment preview fails to render in Chrome.",
            "Session times out too quickly while filling out long forms.",
            "Dashboard charts take a long time to finish loading.",
        ],
        "Low": [
            "Minor alignment issue on the settings page at smaller zoom levels.",
            "Tooltip text on the help icon is slightly cut off.",
            "Keyboard shortcut hint does not show on hover.",
            "Small spacing difference between two buttons on the footer.",
            "Love using the app, request to add a keyboard shortcut for quick search.",
            "Cosmetic typo on one of the secondary help labels.",
        ],
    },
    "Delivery & Service": {
        "High": [
            "Urgent medical or time-sensitive shipment is marked delivered but never arrived.",
            "Order was delivered to the wrong address and contains sensitive items.",
            "Service technician did not show up for a scheduled critical repair.",
            "Entire bulk order arrived damaged and unusable for today's event.",
            "Courier marked package delivered without otp or signature and item is missing.",
            "Critical service line dropped completely with no estimated restoration.",
        ],
        "Medium": [
            "My delivery is three days past the estimated arrival date.",
            "Tracking status has not updated since the package left the hub.",
            "Received the wrong item size and need an exchange.",
            "Delivery slot was rescheduled without prior notice.",
            "Package arrived with a crushed outer box though contents look okay.",
            "Support callback was missed during my selected time window.",
        ],
        "Low": [
            "Can I leave delivery instructions for the courier at the gate?",
            "Asking how to track shipments once dispatched.",
            "Would like to know typical delivery times for standard shipping.",
            "Can I change delivery preference for future orders?",
            "Checking if weekend delivery is available in my city.",
            "Awesome packaging on my last order, quick question about recycling labels.",
        ],
    },
    "General Inquiry": {
        "High": [
            "My account was hacked and I need immediate help even though I picked general inquiry.",
            "Urgent billing fraud happened on my account and I cannot get in.",
            "System is down right now and blocking urgent operations.",
        ],
        "Medium": [
            "Need clarification on plan limits before upgrading my subscription.",
            "How long does standard verification usually take for new users?",
            "Looking for documentation on importing records in bulk.",
            "Can two team members share access under the standard plan?",
            "Question about how SLA response times apply to my account.",
        ],
        "Low": [
            "Where can I find the user guide and FAQ documentation?",
            "Do you have a newsletter or product release notes page?",
            "Just asking how to contact support for non-urgent questions.",
            "Can I suggest a new feature idea for future releases?",
            "Looking for general information about how your platform works.",
            "Great experience so far, where is the link to the privacy policy?",
        ],
    },
}

FILLERS_PREFIX = [
    "",
    "",
    "Hi team, ",
    "Hello support, ",
    "Please help - ",
    "Quick note: ",
    "Hey there, ",
]

FILLERS_SUFFIX = [
    "",
    "",
    " Please look into this.",
    " Thanks for your help.",
    " Need this sorted out.",
    " Let me know what to do.",
    " Appreciate any assistance.",
]

TIERS = ["Free", "Standard", "VIP", "Enterprise"]
SEVERITIES = ["Low", "Medium", "High", "Critical"]
URGENCIES = ["Low", "Medium", "High", "Immediate"]


def mutate_text(text: str, rng: random.Random) -> str:
    if rng.random() < 0.25:
        text = text.lower()
    if rng.random() < 0.2:
        text = (
            text.replace("account", "acount")
            .replace("receive", "recieve")
            .replace("please", "pls")
        )
    if rng.random() < 0.15:
        text = text.rstrip(".") + "!!"
    return text


def compute_priority(ctype: str, severity: str, urgency: str, tier: str, rng: random.Random) -> str:
    score = 0
    score += {"Low": 0, "Medium": 1, "High": 2, "Critical": 3}[severity]
    score += {"Low": 0, "Medium": 1, "High": 2, "Immediate": 3}[urgency]
    if ctype in ("Billing & Payments", "Account & Security") and severity in ("High", "Critical"):
        score += 1
    if tier in ("VIP", "Enterprise") and urgency in ("High", "Immediate"):
        score += 1

    score += rng.choice([-1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1])

    if score >= 5:
        return "High"
    if score >= 2:
        return "Medium"
    return "Low"


def generate_dataset(n_rows: int = 1500, output_csv: str = "complaints.csv") -> pd.DataFrame:
    rng = random.Random(42)
    rows = []

    for i in range(1, n_rows + 1):
        ctype = rng.choice(list(TEMPLATES.keys()))
        severity = rng.choice(SEVERITIES)
        urgency = rng.choice(URGENCIES)
        tier = rng.choice(TIERS)

        priority = compute_priority(ctype, severity, urgency, tier, rng)
        pool = TEMPLATES[ctype].get(priority) or TEMPLATES[ctype]["Medium"]
        base_template = rng.choice(pool)

        prefix = rng.choice(FILLERS_PREFIX)
        suffix = rng.choice(FILLERS_SUFFIX)
        full_text = mutate_text(f"{prefix}{base_template}{suffix}".strip(), rng)

        rows.append(
            {
                "Complaint_ID": f"CMP-{10000 + i}",
                "Base_Template": base_template,
                "Complaint_Text": full_text,
                "Complaint_Type": ctype,
                "Severity": severity,
                "Urgency": urgency,
                "Customer_Tier": tier,
                "Priority": priority,
            }
        )

    df = pd.DataFrame(rows)
    df.to_csv(output_csv, index=False)
    print(f"Generated {len(df)} rows in {output_csv}")
    print(df["Priority"].value_counts())
    return df


if __name__ == "__main__":
    generate_dataset()