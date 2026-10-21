import os

po_path = r"c:\Users\Ayush\Documents\Code\KisanSeva\kisanseva\kisanseva\locale\hi\LC_MESSAGES\django.po"

with open(po_path, 'r', encoding='utf-8') as f:
    content = f.read()

# Split file into message blocks
blocks = content.split('\n\n')
updated_blocks = []

translations = {
    "Create Slot": "स्लॉट बनाएँ",
    "Max Farmers Allowed": "स्वीकृत अधिकतम किसान",
    "Agent Dashboard": "एजेंट डैशबोर्ड",
    "Center:": "केंद्र:",
    "Total Physical Stock": "कुल भौतिक स्टॉक",
    "Avail. to Allocate": "आवंटित करने के लिए उपलब्ध",
    "Total Center Revenue": "कुल केंद्र राजस्व",
    "Create New Slot": "नया स्लॉट बनाएँ",
    "Verify QR": "क्यूआर सत्यापित करें",
    "Upcoming Slots": "आगामी स्लॉट",
    "Farmers:": "किसान:",
    "collected /": "एकत्रित /",
    "booked": "बुक किया हुआ",
    "bags distributed": "वितरित बैग",
    "Historical Slots": "ऐतिहासिक स्लॉट",
    "Pending Late Notices": "लंबित विलंब सूचनाएं",
    "Approve": "मंजूर करें",
    "Reject": "अस्वीकार करें",
    "All Bookings": "सभी बुकिंग",
    "Bags:": "बैग:",
    "My Bookings": "मेरी बुकिंग",
    "View My Bookings": "मेरी बुकिंग देखें",
    "No centers available.": "कोई केंद्र उपलब्ध नहीं है।",
    "No slots available for this center.": "इस केंद्र के लिए कोई स्लॉट उपलब्ध नहीं है।",
    "You are eligible for %(allocated)s bags. You have %(remaining)s remaining.": "आप %(allocated)s बैग के लिए पात्र हैं। आपके पास %(remaining)s शेष हैं।",
    "Please select a distribution center and an available slot before proceeding.": "कृपया आगे बढ़ने से पहले एक वितरण केंद्र और एक उपलब्ध स्लॉट चुनें।",
    "I consent to share my AgriStack data with UreaSeva to access agricultural services. Read Privacy Policy.": "मैं कृषि सेवाओं तक पहुँचने के लिए यूरियासेवा के साथ अपने एग्रीस्टैक डेटा को साझा करने की सहमति देता हूँ। गोपनीयता नीति पढ़ें।",
    "Cannot allocate {max_bags} bags. Only {agent.gss_center.unallocated_stock} bags available for allocation.": "{max_bags} बैग आवंटित नहीं किए जा सकते। आवंटन के लिए केवल {agent.gss_center.unallocated_stock} बैग उपलब्ध हैं।",
    "WARNING: This booking belongs to {booking.slot.gss_center.name}. You cannot distribute it from {agent.gss_center.name}.": "चेतावनी: यह बुकिंग {booking.slot.gss_center.name} की है। आप इसे {agent.gss_center.name} से वितरित नहीं कर सकते।",
    "Successfully distributed {booking.bags_booked} bags. Physical stock updated.": "सफलतापूर्वक {booking.bags_booked} बैग वितरित किए गए। भौतिक स्टॉक अपडेट किया गया।"
}

replaced_count = 0

for block in blocks:
    lines = block.split('\n')
    msgid_val = None
    msgid_index = -1
    msgstr_index = -1
    
    # Locate msgid and msgstr indexes
    for i, line in enumerate(lines):
        if line.startswith('msgid '):
            msgid_val = line[6:].strip('"')
            msgid_index = i
        elif line.startswith('msgstr '):
            msgstr_index = i
            
    # Process multi-line msgid
    if msgid_index != -1 and msgstr_index != -1:
        full_msgid = msgid_val
        curr = msgid_index + 1
        while curr < msgstr_index:
            line = lines[curr].strip()
            if line.startswith('"'):
                full_msgid += line.strip('"')
            curr += 1
            
        if full_msgid in translations:
            # Truncate anything from msgstr to end, and add our single translation line
            lines = lines[:msgstr_index]
            lines.append(f'msgstr "{translations[full_msgid]}"')
            
            # Remove fuzzy flag comments
            clean_lines = []
            for line in lines:
                if line.strip().startswith('#, fuzzy'):
                    continue
                if line.strip().startswith('#|'):
                    continue
                clean_lines.append(line)
            lines = clean_lines
            replaced_count += 1
            
    updated_blocks.append('\n'.join(lines))

content = '\n\n'.join(updated_blocks)
with open(po_path, 'w', encoding='utf-8') as f:
    f.write(content)

print(f"Successfully processed block-based parser. Replacements made: {replaced_count}")
