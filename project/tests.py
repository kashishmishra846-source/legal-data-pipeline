import re
import sys

SECTION_PATTERN = re.compile(
    r'\b(?:section|sec\.?|article|order|rule|clause|sub-section)\s+'
    r'[\dIVXivx]+(?:[A-Za-z])?(?:\([a-zA-Z0-9]+\))*',
    re.IGNORECASE
)

DATE_PATTERN = re.compile(
    r'\b(?:'
    r'\d{1,2}\s+(?:January|February|March|April|May|June|July|August|'
    r'September|October|November|December)\s+\d{4}'
    r'|(?:January|February|March|April|May|June|July|August|'
    r'September|October|November|December)\s+\d{1,2},?\s+\d{4}'
    r'|\d{1,2}[-/]\d{1,2}[-/]\d{2,4}'
    r')\b',
    re.IGNORECASE
)

MONEY_PATTERN = re.compile(
    r'(?:₹|Rs\.?|INR|USD|EUR)\s?[\d,]+(?:\.\d+)?'
    r'(?:\s*(?:crore|lakh|thousand|million|billion))?',
    re.IGNORECASE
)

ACT_PATTERN = re.compile(
    r'\b[A-Z][A-Za-z\s,]+(?:Act|Code|Rules|Regulations|Order|Ordinance)'
    r'(?:,\s*\d{4})?\b'
)


passed = 0
failed = 0

def test(name, condition):
    global passed, failed
    if condition:
        print(f"  PASS - {name}")
        passed += 1
    else:
        print(f"  FAIL - {name}")
        failed += 1


print("\nRunning tests...\n")


print("--- SECTION_REF ---")
test("section 80C", bool(SECTION_PATTERN.search("section 80C of income tax")))
test("section 2(1)(a)", bool(SECTION_PATTERN.search("as per section 2(1)(a) of the act")))
test("Article 14", bool(SECTION_PATTERN.search("Article 14 of the constitution")))
test("Order I Rule 8", bool(SECTION_PATTERN.search("Order I Rule 8 applies here")))
test("sec. 10", bool(SECTION_PATTERN.search("sec. 10 of the act")))


print("\n--- DATE ---")
test("dd-mm-yyyy", bool(DATE_PATTERN.search("from 01-04-2023 onwards")))
test("dd/mm/yyyy", bool(DATE_PATTERN.search("dated 15/08/2022")))
test("12 March 2024", bool(DATE_PATTERN.search("on 12 March 2024 the order")))
test("March 12 2024", bool(DATE_PATTERN.search("March 12 2024 is the date")))
test("no false positive on year only", not bool(DATE_PATTERN.search("in 2024 the law")))


print("\n--- MONEY ---")
test("rupee symbol", bool(MONEY_PATTERN.search("deduction of ₹50,000 is allowed")))
test("INR format", bool(MONEY_PATTERN.search("penalty of INR 10,000 imposed")))
test("USD format", bool(MONEY_PATTERN.search("USD 2,000 was transferred")))
test("Rs. format", bool(MONEY_PATTERN.search("Rs. 5000 fine")))
test("crore", bool(MONEY_PATTERN.search("₹5 crore penalty")))


print("\n--- ACT_NAME ---")
test("Income Tax Act 1961", bool(ACT_PATTERN.search("Income Tax Act, 1961 section")))
test("Companies Act 2013", bool(ACT_PATTERN.search("Companies Act, 2013 applies")))
test("GST Act", bool(ACT_PATTERN.search("GST Act, 2017 notification")))
test("Code of Civil Procedure", bool(ACT_PATTERN.search("Code of Civil Procedure, 1908")))
test("Finance Act", bool(ACT_PATTERN.search("Finance Act, 2023 amendment")))


print(f"\n{passed} passed, {failed} failed out of {passed + failed} tests")

if failed > 0:
    print("some tests failed - check the patterns in ner.py")
    sys.exit(1)
else:
    print("all tests passed!")