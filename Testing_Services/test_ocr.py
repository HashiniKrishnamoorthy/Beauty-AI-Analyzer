from PIL import Image
from services.ocr import extract_text_from_image
import os

print("Current directory:", os.getcwd())
print("Files here:", os.listdir("."))

img = Image.open("sample.jpeg")
text = extract_text_from_image(img)

print("OCR OUTPUT:")
print(text)
