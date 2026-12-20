"""Real-world-style inputs with the answers a person would write down.

Used by test_accuracy.py. These are written the way people actually send details: chat messages in
different dialects, forms with unusual labels, numbered lists, pasted tables, mixed Arabic and English.
For job, education and address the expected text only has to appear inside what Rowify found.
"""

CASES: list[tuple[str, list[dict]]] = [
    (
        "مرحبا، أنا اسمي خالد، عمري 27 سنة، بشتغل محاسب، متزوج وعندي ولد، بحب السفر والطبخ",
        [{"name": "خالد", "age": 27, "job": "محاسب", "marital_status": "married", "hobbies": ["السفر", "الطبخ"]}],
    ),
    (
        "انا نورة من الرياض عمري ٣٢ سنة، معلمة، مطلقة، هواياتي: الرسم و الخياطة",
        [{"name": "نورة", "city": "الرياض", "age": 32, "job": "معلمة", "marital_status": "divorced",
          "hobbies": ["الرسم", "الخياطة"]}],
    ),
    (
        "Full name: Daniel O'Brien\nDOB: 04/07/1988\nOccupation: Nurse\nMarital Status: Divorced\n"
        "Interests: hiking, photography & chess\nMobile: +44 7700 900123\nEmail: dan.obrien@example.org\nCity: Manchester",
        [{"name": "Daniel O'Brien", "birth_date": "1988-07-04", "age": 38, "job": "Nurse", "marital_status": "divorced",
          "hobbies": ["hiking", "photography", "chess"], "phone": "+44 7700 900123",
          "email": "dan.obrien@example.org", "city": "Manchester"}],
    ),
    (
        "Hi! I'm Priya Sharma, 29, a software developer from Pune. Single. I love painting, yoga and reading.",
        [{"name": "Priya Sharma", "age": 29, "job": "software developer", "city": "Pune", "marital_status": "single",
          "hobbies": ["painting", "yoga", "reading"]}],
    ),
    (
        "1- أحمد سالم - 45 سنة - طبيب - متزوج\n2- ليلى حسن - 23 سنة - طالبة - عزباء\n3- يوسف - 60 سنة - متقاعد - أرمل",
        [
            {"name": "أحمد سالم", "age": 45, "job": "طبيب", "marital_status": "married"},
            {"name": "ليلى حسن", "age": 23, "job": "طالبة", "marital_status": "single"},
            {"name": "يوسف", "age": 60, "job": "متقاعد", "marital_status": "widowed"},
        ],
    ),
    (
        "name,age,job,city\nSam Lee,34,Chef,Toronto\nAna Ruiz,41,Architect,Madrid",
        [
            {"name": "Sam Lee", "age": 34, "job": "Chef", "city": "Toronto"},
            {"name": "Ana Ruiz", "age": 41, "job": "Architect", "city": "Madrid"},
        ],
    ),
    (
        "Name: Omar Haddad\nالعمر: 38\nJob: مدير مبيعات\nالحالة الاجتماعية: خاطب\nHobbies: football, gaming",
        [{"name": "Omar Haddad", "age": 38, "job": "مدير مبيعات", "marital_status": "engaged",
          "hobbies": ["football", "gaming"]}],
    ),
    (
        "الاسم: ريم\nتاريخ الميلاد: 15 آذار 1995\nالوظيفة: صيدلانية\nالمدينة: دمشق",
        [{"name": "ريم", "birth_date": "1995-03-15", "age": 31, "job": "صيدلانية", "city": "دمشق"}],
    ),
    (
        "Name: John Smith\nBorn: March 3rd, 1979\nWork: Electrician\nStatus: married",
        [{"name": "John Smith", "birth_date": "1979-03-03", "age": 47, "job": "Electrician", "marital_status": "married"}],
    ),
    (
        "My name is Lucas Martin and I am 41 years old. I work as a teacher in Lyon. I'm married with two kids. "
        "Hobbies: cycling and cooking.",
        [{"name": "Lucas Martin", "age": 41, "job": "teacher", "city": "Lyon", "marital_status": "married",
          "hobbies": ["cycling", "cooking"]}],
    ),
    (
        "سامي، مواليد 1990، يعمل مهندس كهرباء، أعزب، يحب الشطرنج والسباحة",
        [{"name": "سامي", "birth_date": "1990", "job": "مهندس كهرباء", "marital_status": "single",
          "hobbies": ["الشطرنج", "السباحة"]}],
    ),
    (
        "| الاسم | العمر | المهنة |\n|---|---|---|\n| هبة | 26 | مصممة |\n| طارق | 31 | مبرمج |",
        [{"name": "هبة", "age": 26, "job": "مصممة"}, {"name": "طارق", "age": 31, "job": "مبرمج"}],
    ),
    (
        "Name - Fatima Zahra\nAge - 22\nEducation - BSc Biology\nSingle\nPhone - 0612345678",
        [{"name": "Fatima Zahra", "age": 22, "education": "BSc Biology", "marital_status": "single",
          "phone": "0612345678"}],
    ),
    (
        "الاسم الكامل: عبد الله محمود الخطيب\nالجنس: ذكر\nالجنسية: فلسطيني\nالعمر: 52\nالمهنة: تاجر\n"
        "الحالة الاجتماعية: متزوج\nالسكن: رام الله\nالهاتف: 0599 123 456",
        [{"name": "عبد الله محمود الخطيب", "gender": "male", "nationality": "فلسطيني", "age": 52, "job": "تاجر",
          "marital_status": "married", "city": "رام الله", "phone": "0599 123 456"}],
    ),
    (
        "الاسم: منى\nالعمر: 35\nمتزوجة\nتعمل ممرضة\n\nالاسم: كريم\nالعمر: 19\nطالب جامعي\nأعزب\nهواياته: الجيم والبلايستيشن",
        [
            {"name": "منى", "age": 35, "marital_status": "married", "job": "ممرضة"},
            {"name": "كريم", "age": 19, "job": "طالب", "marital_status": "single", "hobbies": ["الجيم", "البلايستيشن"]},
        ],
    ),
    (
        "Emily Chen (41), dentist, married, Boston\nMark Olsen (36), pilot, single, Oslo",
        [
            {"name": "Emily Chen", "age": 41, "job": "dentist", "marital_status": "married", "city": "Boston"},
            {"name": "Mark Olsen", "age": 36, "job": "pilot", "marital_status": "single", "city": "Oslo"},
        ],
    ),
    (
        "Name\tAge\tGender\tJob\nNadia Karim\t28\tFemale\tLawyer\nTom Becker\t55\tMale\tFarmer",
        [
            {"name": "Nadia Karim", "age": 28, "gender": "female", "job": "Lawyer"},
            {"name": "Tom Becker", "age": 55, "gender": "male", "job": "Farmer"},
        ],
    ),
    (
        "اسمي جود، عمري 24، خريجة إدارة أعمال، ساكنة بعمّان، مخطوبة، بحب القهوة والمشي والتصوير",
        [{"name": "جود", "age": 24, "city": "عمان", "marital_status": "engaged",
          "hobbies": ["القهوة", "المشي", "التصوير"]}],
    ),
    (
        "Name: Hassan Ali\nAge: 33\nE-mail: hassan.ali@mail.com\nNationality: Egyptian\nCountry: UAE\nJob: Accountant",
        [{"name": "Hassan Ali", "age": 33, "email": "hassan.ali@mail.com", "nationality": "Egyptian", "country": "UAE",
          "job": "Accountant"}],
    ),
    (
        "الاسم: سلمى يوسف\nتاريخ الميلاد: 2001/9/30\nالحالة الاجتماعية: غير متزوجة\nالهوايات: الكتابة، الموسيقى، الرسم",
        [{"name": "سلمى يوسف", "birth_date": "2001-09-30", "age": 25, "marital_status": "single",
          "hobbies": ["الكتابة", "الموسيقى", "الرسم"]}],
    ),
]

# Written after the rules above were tuned, to check they hold on text they were never fitted to.
HOLDOUT: list[tuple[str, list[dict]]] = [
    (
        "اسمه ماجد، عمره 40 سنة، شغال سواق تكسي، متجوز، ساكن بالزرقاء",
        [{"name": "ماجد", "age": 40, "job": "سواق", "marital_status": "married", "city": "الزرقاء"}],
    ),
    (
        "Name: Chloe Dubois | Age: 31 | City: Paris | Job: Graphic designer | Status: Single",
        [{"name": "Chloe Dubois", "age": 31, "city": "Paris", "job": "Graphic designer", "marital_status": "single"}],
    ),
    (
        "Ali Hassan - 28 - Engineer - Single - Cairo\nSara Mahmoud - 25 - Teacher - Married - Alexandria",
        [
            {"name": "Ali Hassan", "age": 28, "job": "Engineer", "marital_status": "single", "city": "Cairo"},
            {"name": "Sara Mahmoud", "age": 25, "job": "Teacher", "marital_status": "married", "city": "Alexandria"},
        ],
    ),
    (
        "• الاسم: هالة\n• العمر: 44\n• الوظيفة: مديرة مدرسة\n• الحالة الاجتماعية: أرملة\n• الهوايات: الزراعة، الطبخ",
        [{"name": "هالة", "age": 44, "job": "مديرة مدرسة", "marital_status": "widowed", "hobbies": ["الزراعة", "الطبخ"]}],
    ),
    (
        "He is Michael Brown, a 52-year-old lawyer from Chicago. He's divorced and enjoys golf and fishing.",
        [{"name": "Michael Brown", "age": 52, "job": "lawyer", "city": "Chicago", "marital_status": "divorced",
          "hobbies": ["golf", "fishing"]}],
    ),
    (
        "الطالبة رزان أحمد (20 سنة) من إربد، هواياتها: التصميم والقراءة",
        [{"name": "رزان أحمد", "age": 20, "city": "إربد", "hobbies": ["التصميم", "القراءة"]}],
    ),
    (
        "الاسم،العمر،المدينة\nعلي،30،حلب\nفاطمة،27،حمص",
        [{"name": "علي", "age": 30, "city": "حلب"}, {"name": "فاطمة", "age": 27, "city": "حمص"}],
    ),
    (
        "Name: Kenji Tanaka\nDate of birth: 1992-11-23\nGender: M\nNationality: Japanese\nHobbies: anime, karate",
        [{"name": "Kenji Tanaka", "birth_date": "1992-11-23", "age": 34, "gender": "male", "nationality": "Japanese",
          "hobbies": ["anime", "karate"]}],
    ),
    (
        "Lina, 33, pharmacist, engaged",
        [{"name": "Lina", "age": 33, "job": "pharmacist", "marital_status": "engaged"}],
    ),
    (
        "اسمي فيصل وعمري ١٩ سنة وأنا طالب بالجامعة الأردنية",
        [{"name": "فيصل", "age": 19, "job": "طالب"}],
    ),
    (
        "Full Name: Grace Kim\nPhone Number: (555) 123-4567\nE-mail Address: grace.kim@example.com\n"
        "Occupation: Data analyst\nCity of residence: Seattle",
        [{"name": "Grace Kim", "phone": "(555) 123-4567", "email": "grace.kim@example.com", "job": "Data analyst",
          "city": "Seattle"}],
    ),
    (
        "رقم الهاتف: 0795551234\nالاسم: بشار\nالبريد الإلكتروني: bashar@example.com\nالعمل: مهندس برمجيات",
        [{"phone": "0795551234", "name": "بشار", "email": "bashar@example.com", "job": "مهندس برمجيات"}],
    ),
    # A plain sentence with no commas: the job word stands on its own.
    (
        "لينا ٢٥ سنة معلمة من السلط",
        [{"name": "لينا", "age": 25, "job": "معلمة", "city": "السلط"}],
    ),
    (
        "خالد مهندس عمره 30 من عمان",
        [{"name": "خالد", "age": 30, "job": "مهندس", "city": "عمان"}],
    ),
    (
        "رنا ممرضة من اربد عمرها 31 سنة ومتزوجة",
        [{"name": "رنا", "age": 31, "job": "ممرضة", "marital_status": "married"}],
    ),
]
