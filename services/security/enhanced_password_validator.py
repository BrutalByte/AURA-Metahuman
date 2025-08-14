#!/usr/bin/env python3
"""
Enhanced Password Validation with Security Best Practices
"""

import re
import hashlib
from typing import List, Dict, Any
from dataclasses import dataclass

@dataclass
class PasswordValidationResult:
    """Result of password validation."""
    valid: bool
    score: int  # 0-100
    errors: List[str]
    warnings: List[str]
    suggestions: List[str]

class EnhancedPasswordValidator:
    """Enhanced password validator with comprehensive security checks."""
    
    def __init__(self):
        # Common weak passwords (hashed for security)
        self.common_passwords = self._load_common_passwords()
        
        # Password requirements
        self.min_length = 12
        self.max_length = 128
        self.require_uppercase = True
        self.require_lowercase = True
        self.require_digits = True
        self.require_special = True
        self.min_unique_chars = 8
        
        # Patterns to avoid
        self.forbidden_patterns = [
            r'(.)\1{3,}',  # 4+ repeated characters
            r'(012|123|234|345|456|567|678|789|890)',  # Sequential numbers
            r'(abc|bcd|cde|def|efg|fgh|ghi|hij|ijk|jkl|klm|lmn|mno|nop|opq|pqr|qrs|rst|stu|tuv|uvw|vwx|wxy|xyz)',  # Sequential letters
            r'(qwerty|asdfgh|zxcvbn)',  # Keyboard patterns
        ]
    
    def _load_common_passwords(self) -> set:
        """Load common weak passwords (in production, load from file)."""
        common = [
            "password", "123456", "password123", "admin", "qwerty",
            "letmein", "welcome", "monkey", "dragon", "master",
            "shadow", "123456789", "football", "baseball", "superman"
        ]
        return {hashlib.sha256(pwd.lower().encode()).hexdigest() for pwd in common}
    
    def validate_password(self, password: str, username: str = None, 
                         user_info: Dict[str, Any] = None) -> PasswordValidationResult:
        """Comprehensive password validation."""
        errors = []
        warnings = []
        suggestions = []
        score = 0
        
        # Basic length check
        if len(password) < self.min_length:
            errors.append(f"Password must be at least {self.min_length} characters long")
        elif len(password) >= self.min_length:
            score += 20
        
        if len(password) > self.max_length:
            errors.append(f"Password must not exceed {self.max_length} characters")
        
        # Character variety checks
        has_upper = bool(re.search(r'[A-Z]', password))
        has_lower = bool(re.search(r'[a-z]', password))
        has_digit = bool(re.search(r'\d', password))
        has_special = bool(re.search(r'[!@#$%^&*(),.?":{}|<>]', password))
        
        if self.require_uppercase and not has_upper:
            errors.append("Password must contain at least one uppercase letter")
        elif has_upper:
            score += 15
        
        if self.require_lowercase and not has_lower:
            errors.append("Password must contain at least one lowercase letter")
        elif has_lower:
            score += 15
        
        if self.require_digits and not has_digit:
            errors.append("Password must contain at least one digit")
        elif has_digit:
            score += 15
        
        if self.require_special and not has_special:
            errors.append("Password must contain at least one special character")
        elif has_special:
            score += 15
        
        # Unique character count
        unique_chars = len(set(password.lower()))
        if unique_chars < self.min_unique_chars:
            errors.append(f"Password must contain at least {self.min_unique_chars} unique characters")
        else:
            score += min(20, unique_chars * 2)
        
        # Check against common passwords
        password_hash = hashlib.sha256(password.lower().encode()).hexdigest()
        if password_hash in self.common_passwords:
            errors.append("Password is too common and easily guessable")
        
        # Check for forbidden patterns
        for pattern in self.forbidden_patterns:
            if re.search(pattern, password.lower()):
                warnings.append("Password contains predictable patterns")
                score -= 10
                break
        
        # Check against user information
        if username and username.lower() in password.lower():
            errors.append("Password must not contain username")
        
        if user_info:
            for key, value in user_info.items():
                if isinstance(value, str) and len(value) > 3 and value.lower() in password.lower():
                    warnings.append(f"Password should not contain personal information ({key})")
                    score -= 5
        
        # Entropy calculation (simplified)
        entropy = self._calculate_entropy(password)
        if entropy < 50:
            warnings.append("Password has low entropy (predictability)")
        else:
            score += min(20, int(entropy / 5))
        
        # Generate suggestions
        if not errors:
            if score < 70:
                suggestions.append("Consider using a longer password with more variety")
            if not has_special:
                suggestions.append("Add special characters for better security")
            if unique_chars < 10:
                suggestions.append("Use more unique characters")
        
        # Ensure score is within bounds
        score = max(0, min(100, score))
        
        return PasswordValidationResult(
            valid=len(errors) == 0,
            score=score,
            errors=errors,
            warnings=warnings,
            suggestions=suggestions
        )
    
    def _calculate_entropy(self, password: str) -> float:
        """Calculate password entropy (simplified Shannon entropy)."""
        if not password:
            return 0
        
        # Character set size estimation
        charset_size = 0
        if re.search(r'[a-z]', password):
            charset_size += 26
        if re.search(r'[A-Z]', password):
            charset_size += 26
        if re.search(r'\d', password):
            charset_size += 10
        if re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
            charset_size += 32
        
        # Entropy = log2(charset_size) * length
        import math
        if charset_size > 0:
            return math.log2(charset_size) * len(password)
        return 0
    
    def generate_secure_password(self, length: int = 16) -> str:
        """Generate a cryptographically secure password."""
        import secrets
        import string
        
        # Ensure we have all required character types
        chars = []
        chars.extend(secrets.choice(string.ascii_lowercase) for _ in range(2))
        chars.extend(secrets.choice(string.ascii_uppercase) for _ in range(2))
        chars.extend(secrets.choice(string.digits) for _ in range(2))
        chars.extend(secrets.choice('!@#$%^&*(),.?":{}|<>') for _ in range(2))
        
        # Fill remaining length with random characters
        all_chars = string.ascii_letters + string.digits + '!@#$%^&*(),.?":{}|<>'
        chars.extend(secrets.choice(all_chars) for _ in range(length - len(chars)))
        
        # Shuffle to avoid predictable patterns
        secrets.SystemRandom().shuffle(chars)
        
        return ''.join(chars)