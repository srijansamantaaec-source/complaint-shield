import pandas as pd
import numpy as np

np.random.seed(42)

high_templates = [
    ("Account Security", "My account was hacked and unauthorized transactions are happening right now. Lock it immediately."),
    ("Account Security", "Someone changed my password and locked me out of my account. This is an emergency."),
    ("Billing & Payment", "My payment failed but money was deducted twice from my bank account. I need an urgent refund."),
    ("Billing & Payment", "I was overcharged by a huge amount on my invoice and my card is blocked."),
    ("Technical Issue", "The entire system crashed during a live client demo and we are losing business."),
    ("Technical Issue", "Critical server outage: nobody on our team can log in or access our data."),
    ("Product Defect", "The device overheated and sparked when plugged in. Serious safety hazard."),
    ("Product Defect", "Received a completely shattered and unusable product right before our deadline."),
]

medium_templates = [
    ("Delivery Delay", "My order is delayed by four days and the tracking status has not updated."),
    ("Delivery Delay", "The courier missed the scheduled delivery window and I have no new ETA."),
    ("Technical Issue", "The mobile app keeps freezing whenever I try to export a PDF report."),
    ("Technical Issue", "Notifications are not syncing properly between my laptop and phone."),
    ("Billing & Payment", "My promo code did not apply at checkout and I need a billing adjustment."),
    ("Product Defect", "One of the buttons on the unit is sticking and feels loose out of the box."),
    ("Product Defect", "The battery drains much faster than advertised during normal use."),
    ("Billing & Payment", "I have not received my GST invoice for last month's subscription payment."),
]

low_templates = [
    ("General Inquiry", "How do I change my profile picture and display name in account settings?"),
    ("General Inquiry", "Can you share the user manual or documentation for the latest update?"),
    ("General Inquiry", "Where can I view my past order history from last year?"),
    ("General Inquiry", "Just wondering if you plan to add dark mode in a future release."),
    ("General Inquiry", "How do I unsubscribe from promotional newsletters while keeping order alerts?"),
    ("Technical Issue", "There is a minor spelling typo on the settings page header."),
    ("Delivery Delay", "Can I update my delivery instructions to leave the parcel with reception?"),
    ("Billing & Payment", "How do I update my saved credit card before next month's renewal?"),
]

modifiers = [
    "", " Please help.", " Need assistance soon.", " Thank you.",
    " This is frustrating.", " Waiting for a response."
]

tiers = ["Standard", "Premium", "Enterprise"]
rows = []

for i in range(1500):
    r = np.random.rand()
    if r < 0.33:
        c_type, text = high_templates[np.random.randint(len(high_templates))]
        priority, severity, urgency, impact = "High", np.random.randint(4, 6), np.random.randint(4, 6), "High"
    elif r < 0.67:
        c_type, text = medium_templates[np.random.randint(len(medium_templates))]
        priority, severity, urgency, impact = "Medium", np.random.randint(2, 5), np.random.randint(2, 5), "Medium"
    else:
        c_type, text = low_templates[np.random.randint(len(low_templates))]
        priority, severity, urgency, impact = "Low", np.random.randint(1, 3), np.random.randint(1, 3), "Low"

    full_text = text + np.random.choice(modifiers)
    tier = np.random.choice(tiers, p=[0.6, 0.25, 0.15])
    rows.append([f"CMP-{1001 + i}", c_type, full_text, severity, urgency, impact, tier, priority])

df = pd.DataFrame(rows, columns=[
    "Complaint_ID", "Complaint_Type", "Complaint_Text",
    "Severity", "Urgency", "Customer_Impact", "Customer_Tier", "Priority"
])

df.to_csv("complaints.csv", index=False)
print("Dataset created: complaints.csv (1500 rows with Complaint_Text)")