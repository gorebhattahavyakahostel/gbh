import re

EMAIL_REGEX = re.compile(r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$')
MOBILE_REGEX = re.compile(r'^[6-9]\d{9}$') # Standard 10-digit Indian mobile number

FILE_SIGNATURES = {
    'pdf': b'%PDF',
    'png': b'\x89PNG\r\n\x1a\n',
    'jpg': b'\xff\xd8\xff',
    'jpeg': b'\xff\xd8\xff'
}

def is_valid_email(email: str) -> bool:
    if not email or not isinstance(email, str):
        return False
    return bool(EMAIL_REGEX.match(email.strip()))

def is_valid_mobile(mobile: str) -> bool:
    if not mobile or not isinstance(mobile, str):
        return False
    return bool(MOBILE_REGEX.match(mobile.strip()))

def validate_file_signature(file_stream, ext: str) -> bool:
    """Validate magic file signatures for PDF, PNG, JPG/JPEG to prevent spoofed uploads."""
    ext = ext.lower().strip('.')
    expected_header = FILE_SIGNATURES.get(ext)
    if not expected_header:
        return False
    
    current_pos = file_stream.tell()
    file_stream.seek(0)
    header = file_stream.read(len(expected_header))
    file_stream.seek(current_pos)
    
    return header.startswith(expected_header)
