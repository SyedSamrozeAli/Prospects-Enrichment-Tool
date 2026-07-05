# Substring signatures matched against rendered page HTML (lowercased).
# Booking vendors: presence of any substring = the clinic has online booking.
BOOKING_VENDORS = {
    "calendly": ["calendly.com"],
    "acuity": ["acuityscheduling.com", "app.acuityscheduling.com"],
    "zocdoc": ["zocdoc.com"],
    "nexhealth": ["nexhealth.com"],
    "localmed": ["localmed.com"],
    "sesame": ["sesamecommunications.com"],
    "weave": ["getweave.com"],
    "solutionreach": ["solutionreach.com"],
    "patientpop_tebra": ["patientpop.com", "tebra.com"],
    "doctolib": ["doctolib."],
    "vezeeta": ["vezeeta.com"],
    "okadoc": ["okadoc.com"],
    "cliniko": ["cliniko.com"],
    "jane_app": ["jane.app"],
    "mindbody": ["mindbodyonline.com", "mindbody.io"],
    "vagaro": ["vagaro.com"],
    "simplepractice": ["simplepractice.com"],
    "setmore": ["setmore.com"],
    "square_appointments": ["squareup.com/appointments", "square.site"],
    "booksy": ["booksy.com"],
    "fresha": ["fresha.com"],
    "vetstoria": ["vetstoria.com"],
    "petdesk": ["petdesk.com"],
    "demandforce": ["demandforce.com"],
    "revenuewell": ["revenuewell.com"],
    "yapi": ["yapiapp.com"],
}

# Existing chat/automation widgets (competitive signal — already automating something).
AUTOMATION_WIDGETS = {
    "intercom": ["widget.intercom.io", "intercom.io"],
    "drift": ["js.driftt.com", "drift.com"],
    "tidio": ["code.tidio.co"],
    "podium": ["podium.com"],
    "birdeye": ["birdeye.com"],
    "livechat": ["cdn.livechatinc.com"],
    "tawkto": ["embed.tawk.to"],
    "hubspot_chat": ["js.hs-scripts.com", "js.usemessages.com"],
    "olark": ["static.olark.com"],
    "zendesk_chat": ["zdassets.com", "zopim"],
    "fb_messenger": ["connect.facebook.net"],
    "voiceflow": ["voiceflow.com"],
    "chatbase": ["chatbase.co"],
}

# Per-category service keywords, matched against visible page text (lowercased).
# Order matters: first match found in page text order wins as signature_service.
SERVICE_KEYWORDS = {
    "dental": ["invisalign", "veneers", "dental implants", "teeth whitening", "root canal",
               "clear aligners", "same-day crowns", "orthodontics", "wisdom teeth"],
    "aesthetic": ["botox", "dermal filler", "laser hair removal", "coolsculpting",
                  "microneedling", "hydrafacial", "chemical peel", "lip filler", "prp"],
    "vet": ["tplo", "wellness exam", "dental cleaning", "spay and neuter", "grooming",
            "vaccinations", "surgery", "orthopedic"],
    "chiro": ["spinal adjustment", "sports injury", "prenatal care", "decompression therapy",
              "auto accident injury", "posture correction"],
    "pt": ["sports rehab", "post-surgical rehab", "pediatric therapy", "occupational therapy",
           "manual therapy", "dry needling"],
    "derm": ["mohs surgery", "acne treatment", "psoriasis", "skin cancer screening",
             "eczema", "cosmetic dermatology"],
    "ophthalmology": ["lasik", "cataract surgery", "glaucoma", "dry eye", "retina",
                       "corneal transplant"],
    "general": ["primary care", "urgent care", "wellness exam", "telehealth"],
}

TYPE_CATEGORY_RULES = [
    ("dental", ["dental", "dentist", "orthodont"]),
    ("aesthetic", ["aesthetic", "med spa", "medspa", "laser hair", "plastic surgery", "cosmetic"]),
    ("vet", ["veterinary", "vet clinic", "animal"]),
    ("chiro", ["chiropractic"]),
    ("pt", ["physical therapy", "rehab"]),
    ("derm", ["dermatology"]),
    ("ophthalmology", ["ophthalmology", "eye clinic", "vision"]),
]


def classify_type(type_str: str) -> str:
    t = (type_str or "").lower()
    for category, keywords in TYPE_CATEGORY_RULES:
        if any(k in t for k in keywords):
            return category
    return "general"
