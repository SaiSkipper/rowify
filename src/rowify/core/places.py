"""Well-known cities and countries, so "من الرياض" or a lone "Boston" in a list can be read as a place.

Only used where nothing else says what a word is: a labelled "City:" line accepts any place at all.
"""

from __future__ import annotations

from .text import fold

# Multi-word names are written with underscores and turned into spaces below.
_AR_CITIES = """
عمان عمّان الزرقاء إربد اربد العقبة السلط مادبا جرش الكرك معان المفرق الطفيلة عجلون الرمثا
القدس رام_الله نابلس الخليل بيت_لحم جنين طولكرم قلقيلية أريحا اريحا غزة خان_يونس رفح الناصرة حيفا يافا عكا اللد الرملة
دمشق الشام حلب حمص حماة اللاذقية طرطوس دير_الزور الرقة الحسكة القامشلي درعا السويداء إدلب ادلب
بيروت طرابلس صيدا زحلة جبيل بعلبك النبطية جونيه
بغداد البصرة الموصل أربيل اربيل كركوك النجف كربلاء السليمانية الحلة الناصرية
الرياض جدة مكة المدينة_المنورة الدمام الظهران الطائف تبوك أبها ابها بريدة حائل جازان نجران ينبع الأحساء الاحساء القطيف خميس_مشيط
الكويت الجهراء الأحمدي الاحمدي حولي الفروانية
الدوحة الوكرة الريان المنامة المحرق مسقط صلالة صحار نزوى
دبي أبوظبي أبو_ظبي ابوظبي ابو_ظبي الشارقة عجمان رأس_الخيمة الفجيرة أم_القيوين
صنعاء عدن تعز الحديدة المكلا
القاهرة الإسكندرية الاسكندرية الجيزة بورسعيد السويس الأقصر الاقصر أسوان اسوان المنصورة
طنطا الزقازيق أسيوط اسيوط الإسماعيلية دمياط الغردقة شرم_الشيخ بنها الفيوم المنيا سوهاج
الخرطوم أم_درمان بورتسودان
طرابلس بنغازي مصراتة
تونس صفاقس سوسة القيروان بنزرت
الجزائر وهران قسنطينة عنابة سطيف البليدة
الرباط الدار_البيضاء الدارالبيضاء فاس مراكش طنجة أكادير اكادير مكناس وجدة تطوان
نواكشوط مقديشو جيبوتي
إسطنبول اسطنبول أنقرة انقرة إزمير ازمير بورصة طهران مشهد كابول كراتشي لاهور إسلام_آباد اسلام_اباد دلهي مومباي
لندن باريس برلين مدريد روما ميلانو أمستردام امستردام بروكسل فيينا ستوكهولم أوسلو اوسلو كوبنهاغن هلسنكي أثينا اثينا
موسكو كييف وارسو براغ بودابست بوخارست صوفيا لشبونة برشلونة ميونخ هامبورغ فرانكفورت مانشستر برمنغهام جنيف زيورخ
نيويورك واشنطن شيكاغو لوس_أنجلوس لوس_انجلوس هيوستن ديترويت بوسطن سان_فرانسيسكو ميامي تورونتو مونتريال فانكوفر أوتاوا اوتاوا
سيدني ملبورن طوكيو بكين شنغهاي سيول بانكوك سنغافورة كوالالمبور جاكرتا مانيلا ساو_باولو بوينس_آيرس مكسيكو
"""

_AR_COUNTRIES = """
الأردن الاردن فلسطين سوريا سورية لبنان العراق السعودية المملكة_العربية_السعودية الكويت قطر البحرين عمان سلطنة_عمان
الإمارات الامارات اليمن مصر السودان ليبيا تونس الجزائر المغرب موريتانيا الصومال جيبوتي تركيا إيران ايران
ألمانيا المانيا فرنسا بريطانيا إنجلترا انجلترا إيطاليا ايطاليا إسبانيا اسبانيا السويد النرويج الدنمارك هولندا بلجيكا النمسا سويسرا
اليونان روسيا أوكرانيا اوكرانيا بولندا أمريكا امريكا الولايات_المتحدة كندا أستراليا استراليا البرازيل الأرجنتين الارجنتين المكسيك
الهند باكستان الصين اليابان كوريا ماليزيا إندونيسيا اندونيسيا
"""

_EN_CITIES = """
Amman Zarqa Irbid Aqaba Jerusalem Ramallah Nablus Hebron Bethlehem Jenin Gaza Nazareth Haifa Jaffa
Damascus Aleppo Homs Hama Latakia Tartus Beirut Tripoli Sidon Tyre Baghdad Basra Mosul Erbil Kirkuk Najaf Karbala
Riyadh Jeddah Mecca Makkah Medina Dammam Khobar Dhahran Taif Tabuk Abha Kuwait_City Doha Manama Muscat Salalah
Dubai Abu_Dhabi Sharjah Ajman Al_Ain Sanaa Aden Cairo Alexandria Giza Luxor Aswan Mansoura Hurghada Khartoum
Benghazi Misrata Tunis Sfax Sousse Algiers Oran Rabat Casablanca Fez Fes Marrakesh Marrakech Tangier Agadir
Istanbul Ankara Izmir Tehran Kabul Karachi Lahore Islamabad Delhi New_Delhi Mumbai Bangalore Bengaluru Pune Chennai
Hyderabad Kolkata Dhaka Colombo Kathmandu
London Manchester Birmingham Liverpool Leeds Glasgow Edinburgh Bristol Dublin Paris Lyon Marseille Toulouse
Berlin Munich Hamburg Frankfurt Cologne Madrid Barcelona Valencia Seville Lisbon Porto Rome Milan Naples Turin
Amsterdam Rotterdam Brussels Vienna Zurich Geneva Stockholm Oslo Copenhagen Helsinki Athens Warsaw Krakow Prague Budapest
Bucharest Belgrade Kyiv Kiev Moscow
New_York Washington Boston Chicago Los_Angeles San_Francisco Seattle Houston Dallas Miami Atlanta Denver Detroit
Philadelphia Phoenix San_Diego Las_Vegas Toronto Montreal Vancouver Ottawa Calgary Mexico_City
Sydney Melbourne Brisbane Perth Auckland Tokyo Osaka Seoul Beijing Shanghai Hong_Kong Taipei Singapore Bangkok
Kuala_Lumpur Jakarta Manila Hanoi Sao_Paulo Rio_de_Janeiro Buenos_Aires Lima Bogota Santiago Nairobi Lagos Accra
Johannesburg Cape_Town Addis_Ababa
"""

_EN_COUNTRIES = """
Palestine Syria Lebanon Iraq Saudi_Arabia Kuwait Qatar Bahrain Oman UAE United_Arab_Emirates Yemen Egypt Sudan
Libya Tunisia Algeria Morocco Mauritania Somalia Turkey Iran Pakistan India Bangladesh China Japan Korea Malaysia
Indonesia Philippines Germany France UK United_Kingdom England Scotland Ireland Italy Spain Portugal Netherlands Belgium
Austria Switzerland Sweden Norway Denmark Finland Greece Poland Ukraine Russia USA United_States America Canada Mexico
Brazil Argentina Australia Nigeria Kenya
"""


def _names(block: str) -> set[str]:
    return {fold(w.replace("_", " ")) for w in block.split()}


# Left out on purpose: places that are also everyday words or first names (صور، العين، الخبر, Nice, Jordan, Sofia...).
CITIES = _names(_AR_CITIES) | _names(_EN_CITIES)
COUNTRIES = _names(_AR_COUNTRIES) | _names(_EN_COUNTRIES)


def place_kind(text: str) -> str | None:
    """ "city" or "country" for a well-known place name, else None."""
    folded = fold(text.strip())
    if folded in CITIES:
        return "city"
    if folded in COUNTRIES:
        return "country"
    return None
