def tr_lower(s: str) -> str:
    """Python'un varsayilan str.lower()'i Turkce 'İ' (U+0130) karakterini
    'i' + birlesik nokta (U+0069 U+0307) yapar, duz 'i' ile birebir eslesmez.
    Bu da 'İade'.lower() icinde 'iade' aramayi sessizce basarisiz kilar.
    Anahtar kelime eslestirmesinden once bu iki harfi elle ayarlariz."""
    return s.replace("İ", "i").replace("I", "ı").lower()
