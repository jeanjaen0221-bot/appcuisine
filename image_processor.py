import pytesseract
from PIL import Image

def extract_text_from_image(image_path: str) -> str:
    # Load the image from the path
    image = Image.open(image_path)
    # Use Tesseract to extract text in both French and Dutch
    text = pytesseract.image_to_string(image, lang='fra+ned')
    print("Extracted Text:", text)
    return text
