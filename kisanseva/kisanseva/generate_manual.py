from docx import Document
from docx.shared import Pt, Inches

doc = Document()
doc.add_heading('KisanSeva - Complete Project Guide & Manual', 0)

# 1. Introduction
doc.add_heading('1. Project Introduction', level=1)
doc.add_paragraph(
    "KisanSeva is a robust, multi-portal digital infrastructure designed to streamline the equitable distribution of government-subsidized fertilizers to farmers. "
    "By completely digitizing the inventory supply chain and slot booking mechanisms, KisanSeva eradicates black market hoarding, prevents long physical queues, "
    "and introduces profound transparency across the agricultural distribution network."
)

# 2. Portals
doc.add_heading('2. The Three Pillars (Portals)', level=1)
doc.add_paragraph("The ecosystem comprises three primary applications, working in tandem over a centralized database:")

doc.add_heading('2.1 FasalSetu (Farmer Portal)', level=2)
doc.add_paragraph(
    "• Mechanism: Farmers log in using their encrypted KISAN IDs. The system displays real-time fertilizer stock available at their officially mapped distribution center.\n"
    "• Booking Engine: Farmers select an available time slot and book a specific number of fertilizer bags (capped by their remaining allocated limit based on land area).\n"
    "• QR & Payments: After booking, they receive a digital receipt with a QR code and an integrated map pointing to the center."
)

doc.add_heading('2.2 DistributionSeva (Agent Portal)', level=2)
doc.add_paragraph(
    "• Mechanism: Distribution agents log in using SSO credentials to oversee their assigned center's daily operations.\n"
    "• Fulfillment: Agents scan the farmer's QR code or enter their reference ID to verify the booking. Once verified, the physical bags are handed over and marked as 'Distributed' in real-time.\n"
    "• Walk-in Support: Agents can create on-the-spot bookings (using an OTP system sent to the farmer's registered mobile number) to ensure digitally illiterate farmers are not left out."
)

doc.add_heading('2.3 ERP Dashboard (Admin/Govt Portal)', level=2)
doc.add_paragraph(
    "• Mechanism: An overarching master dashboard for state administrators to monitor the entire state's stock, allocations, and compliance.\n"
    "• Inventory Management: Admin can allocate stock directly to distribution centers.\n"
    "• Farmer Directory: A unified, searchable database of every registered farmer, their land area, remaining allocation balance, booking history, and active penalties."
)

# 3. Security
doc.add_heading('3. Security Features & Anti-Hoarding Mechanisms', level=1)
doc.add_paragraph(
    "1. Strict Device Fingerprinting & API Rate Limiting: The server integrates a custom SecurityMiddleware that intercepts every request. If any device (tracked via IP and User-Agent fingerprinting) throws three '403 Forbidden' errors (suggesting malicious bot polling or brute force), it is permanently blacklisted. This prevents automated scrapers from stealing inventory data.\n"
    "2. Database Encryption: Highly sensitive data points like the Farmer's KISAN ID, Name, and Phone number are shielded using standard Database-level encryption. Even in the event of a raw database dump leak, PII remains secure.\n"
    "3. No-Show Penalties: If a farmer books a slot but fails to collect the bags ('No-Show'), the system automatically penalizes them. They are forbidden from booking another slot until midnight of the following day. This deters hoarding of digital slots.\n"
    "4. Global Stock Synchronization: Real-time API endpoints ensure that the second a bag is allocated or distributed, the new stock tally reflects across all active sessions instantly, preventing double-bookings."
)

# 4. Wireframe
doc.add_heading('4. Workflow Wireframe', level=1)
doc.add_paragraph(
    "[ Government/ERP ] --> Allocates 10,000 Bags --> [ GSS Center ]\n"
    "                                                     |\n"
    "[ Farmer via FasalSetu ] --> Checks Stock & Books Slot --> (Stock goes to 'Reserved')\n"
    "                                                     |\n"
    "           (Farmer travels to center on specified date/time)\n"
    "                                                     |\n"
    "[ Agent via DistributionSeva ] --> Scans QR --> Confirms Identity --> Distributes\n"
    "                                                     |\n"
    "                         (Stock is permanently deducted from System)"
)

# 5. Online Booking Advantages
doc.add_heading('5. The Impact of Online Booking', level=1)
doc.add_paragraph(
    "• Time Savings for Farmers: Zero queuing. Farmers arrive at their exact 30-minute window, collect the bags, and leave. This prevents the loss of crucial daily-wage hours.\n"
    "• Predictable Operations for Agents: Centers know exactly how many bags to prepare for the day and can manage crowd control efficiently.\n"
    "• Data-Driven Governance: The government can track fertilizer burn-rates geographically, allowing them to predict shortages and dispatch trucks before a crisis hits."
)

doc.save(r'c:\Users\Ayush\Documents\KisanSeva_Project_Manual.docx')
