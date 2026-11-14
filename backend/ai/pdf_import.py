import PyPDF2

def extract_code_from_pdf(file) -> str:
    reader = PyPDF2.PdfReader(file)
    text = ""

    for page in reader.pages:
        text += page.extract_text() + "\n"

    return text.strip()
