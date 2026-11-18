import re
import pytesseract
from PIL import Image
from pdf2image import convert_from_path
from pdf2image.exceptions import PDFInfoNotInstalledError, PDFPageCountError, PDFSyntaxError

# â”€â”€ CONFIGURATION â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
POPPLER_PATH = r"C:\Users\Felna Tech\Downloads\Release-26.09.0-0\poppler-26.09.0\Library\bin"

def scan_passport(file_path):
    """
    Takes a file path (image or PDF), extracts the MRZ, 
    and returns a dictionary of parsed data.
    """
    text = ""
    
    # CRITICAL FIX: Whitelist only the characters that actually exist in an MRZ.
    # This stops Tesseract from hallucinating 'K's and other letters.
    custom_config = r'--oem 3 --psm 6 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789<'
    
    try:
        if file_path.lower().endswith(".pdf"):
            images = convert_from_path(file_path, poppler_path=POPPLER_PATH)
            if images:
                text = pytesseract.image_to_string(images[0], config=custom_config)
        else:
            img = Image.open(file_path)
            text = pytesseract.image_to_string(img, config=custom_config)
            
    except (OSError, ValueError, pytesseract.TesseractNotFoundError,
            pytesseract.TesseractError, PDFInfoNotInstalledError,
            PDFPageCountError, PDFSyntaxError) as e:
        print(f"OCR Error: {e}")
        return None

    # Find lines that contain the MRZ filler characters "<<"
    lines = [line.strip().upper() for line in text.split("\n") if "<<" in line]
    
    if len(lines) < 2:
        return None 

    # Clean up OCR noise (keep only A-Z, 0-9, and <)
    line1 = re.sub(r'[^A-Z<]', '', lines[0])
    line2 = re.sub(r'[^A-Z0-9<]', '', lines[1])

    data = {
        "full_name": "",
        "passport_number": "",
        "date_of_birth": "",
        "gender": "",
    }

    try:
        # --- Parse Name from Line 1 ---
        line1_clean = line1.rstrip("<")
        
        if len(line1_clean) > 5:
            name_part = line1_clean[5:]
            
            if "<<" in name_part:
                surname_raw, given_names_raw = name_part.split("<<", 1)
            else:
                surname_raw = name_part
                given_names_raw = ""
            
            # CRITICAL FIX: Remove trailing 'K's from the given names.
            # If the MRZ was MD<ABDUR<MAHIM<<<<, and OCR read the <<<< as KKKK, 
            # this regex will strip the Ks and spaces from the end.
            given_names_raw = re.sub(r'[<\sK]+$', '', given_names_raw)
            
            # Replace < with spaces, then collapse multiple spaces into one
            surname = re.sub(r'\s+', ' ', surname_raw.replace("<", " ")).strip()
            given_names = re.sub(r'\s+', ' ', given_names_raw.replace("<", " ")).strip()
            
            # Combine them (Given Names first, then Surname)
            if given_names:
                data["full_name"] = f"{given_names} {surname}"
            else:
                data["full_name"] = surname

        # --- Parse Line 2 ---
        data["passport_number"] = line2[0:9].replace("<", "").strip()

        dob_raw = line2[13:19]
        if len(dob_raw) == 6 and dob_raw.isdigit():
            yy = int(dob_raw[0:2])
            mm = dob_raw[2:4]
            dd = dob_raw[4:6]
            year = 1900 + yy if yy > 30 else 2000 + yy
            data["date_of_birth"] = f"{year}-{mm}-{dd}"

        gender_char = line2[20]
        if gender_char == "M":
            data["gender"] = "male"
        elif gender_char == "F":
            data["gender"] = "female"

    except (IndexError, ValueError) as e:
        print(f"Parsing Error: {e}")
        return None

    return data

