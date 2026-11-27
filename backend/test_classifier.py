from classifier import classify

# (اسم الملف، المادة، النوع، السنة) المتوقعة
cases = [
    ("إمتحان الفيزياء 2018.pdf", "فيزياء", "exam", 2018),
    ("إمتحان_الفيزياء_2023.pdf", "فيزياء", "exam", 2023),
    ("إمتحان_الفيزياء_202.3.pdf", "فيزياء", "exam", 2023),
    ("حلول امتحان الرياضيات 2022.pdf", "رياضيات", "solution", 2022),
    ("مذكرة الكيمياء.pdf", "كيمياء", "summary", None),
    ("كتاب الأحياء.pdf", "أحياء", "book", None),
    ("امتحان اللغة الإنجليزية 2021.pdf", "الإنجليزية", "exam", 2021),
    ("امتحان التربية الاسلامية 2019.pdf", "التربية الإسلامية", "exam", 2019),
    ("امتحان الحاسوب 2020.pdf", "حاسوب", "exam", 2020),
]

for i, (name, subject, kind, year) in enumerate(cases, start=1):
    got = classify(name)
    ok = (got["subject"], got["kind"], got["year"]) == (subject, kind, year)
    print(i, "OK" if ok else "FAIL")