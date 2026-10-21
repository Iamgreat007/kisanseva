import re

translations = {
    "Agent": "एजेंट",
    "Login": "लॉगिन",
    "Sign in with SSOID.": "SSOID के साथ साइन इन करें।",
    "SSOID": "SSOID",
    "Log in": "लॉग इन",
    "OTP": "ओटीपी",
    "ENTER OTP": "ओटीपी दर्ज करें",
    "Verify OTP": "ओटीपी सत्यापित करें",
    "Logout": "लॉग आउट",
    "Welcome Back!": "वापसी पर स्वागत है!",
    "Current Season:": "वर्तमान मौसम:",
    "View Today's Booking": "आज की बुकिंग देखें",
    "Book a Slot for Urea": "यूरिया के लिए स्लॉट बुक करें",
    "View Farm details": "खेत का विवरण देखें",
    "Farmer": "किसान",
    "Sign in to continue.": "जारी रखने के लिए साइन इन करें।",
    "KISAN ID/MOBILE NUMBER": "किसान आईडी/मोबाइल नंबर",
    "I consent to share my AgriStack data with UreaSeva to access agricultural services. Read Privacy Policy.": "मैं अपनी एग्रीस्टैक जानकारी साझा करने की सहमति देता हूँ।",
    "NEXT": "अगला",
    "Use Aadhar?": "आधार का उपयोग करें?",
    "Use KISAN ID?": "किसान आईडी का उपयोग करें?",
    "Choose Portal": "पोर्टल चुनें",
    "Fasal Setu (Farmer)": "फसल सेतु (किसान)",
    "Distribution Seva (Agent)": "वितरण सेवा (एजेंट)",
    "Please complete the CAPTCHA.": "कृपया कैप्चा पूरा करें।",
    "CAPTCHA verification failed. Please try again.": "कैप्चा सत्यापन विफल। कृपया पुनः प्रयास करें।",
    "Farmer ID not found in database.": "डेटाबेस में किसान आईडी नहीं मिली।",
    "Invalid OTP. Use 123456": "अमान्य ओटीपी। 123456 का प्रयोग करें",
    "SSOID not found.": "SSOID नहीं मिला।",
    "Invalid OTP.": "अमान्य ओटीपी।",
    "Invalid date or time format.": "अमान्य तिथि या समय प्रारूप।",
    "Slots can only be created for today or tomorrow.": "स्लॉट केवल आज या कल के लिए बनाए जा सकते हैं।",
    "Cannot create a slot in the past.": "अतीत में स्लॉट नहीं बना सकते।",
    "Slot start time must be at least 12 hours from now.": "स्लॉट शुरू होने का समय कम से कम 12 घंटे होना चाहिए।",
    "Max Farmers Allowed must be greater than 0.": "किसानों की संख्या 0 से अधिक होनी चाहिए।",
    "Bags to Allocate must be greater than 0.": "बैग 0 से अधिक होने चाहिए।",
    "Booking not found.": "बुकिंग नहीं मिली।",
    "English": "अंग्रेज़ी",
    "Hindi": "हिंदी",
    "Urea Slot": "यूरिया स्लॉट",
    "Booking": "बुकिंग",
    "Select Distribution centre closest to you": "अपने निकटतम वितरण केंद्र का चयन करें",
    "Select an available slot from a distribution center closest to you": "अपने निकटतम वितरण केंद्र से उपलब्ध स्लॉट का चयन करें",
    "No slots available right now.": "अभी कोई स्लॉट उपलब्ध नहीं है।",
    "Number of Bags to Book:": "बुक करने के लिए बैग की संख्या:",
    "Payment Method:": "भुगतान विधि:",
    "Pay Online": "ऑनलाइन भुगतान करें",
    "Cash on Delivery": "कैश ऑन डिलीवरी",
    "You are eligible for %(farmer.allocated_bags)s bags. You have %(farmer.remaining_allocation)s remaining.": "आप %(farmer.allocated_bags)s बैग के लिए पात्र हैं। आपके पास %(farmer.remaining_allocation)s शेष हैं।"
}

with open('locale/hi/LC_MESSAGES/django.po', 'r', encoding='utf-8') as f:
    content = f.read()

# Replace msgstr "" with translated msgstr "..."
def replacer(match):
    msgid = match.group(1).replace('\\"', '"').replace('\n"', '')
    if msgid in translations:
        return f'msgid "{match.group(1)}"\nmsgstr "{translations[msgid]}"'
    return match.group(0)

# Simplistic regex to match msgid "..."\nmsgstr ""
new_content = re.sub(r'msgid\s+"(.*)"\nmsgstr\s+""', replacer, content)

with open('locale/hi/LC_MESSAGES/django.po', 'w', encoding='utf-8') as f:
    f.write(new_content)

print("Translations applied.")
