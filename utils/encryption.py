from cryptography.fernet import Fernet
from backend.config import settings

# Initialize cipher with the key from settings
# The key must be a 32-url-safe-base64-encoded-byte string
cipher_suite = Fernet(settings.CHAT_ENCRYPTION_KEY.encode())

def encrypt_content(content: str) -> str:
    """Encrypt plain text to a secure scrambled string."""
    if not content:
        return content
    # Fernet expects bytes, returns bytes
    cipher_text = cipher_suite.encrypt(content.encode())
    return cipher_text.decode()

def decrypt_content(cipher_text: str) -> str:
    """Decrypt a scrambled string back to plain text."""
    if not cipher_text:
        return cipher_text
    try:
        decrypted_text = cipher_suite.decrypt(cipher_text.encode())
        return decrypted_text.decode()
    except Exception as e:
        print(f"Decryption error: {e}")
        # Return a fallback in case of corruption, but don't crash
        return "[Encrypted/Corrupted Message]"
