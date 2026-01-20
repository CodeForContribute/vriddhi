package com.tensorportfolio.core.utils

import java.math.BigDecimal
import java.util.regex.Pattern

/**
 * Utility class for input validation across the app.
 */
object ValidationUtils {

    // Email validation pattern (RFC 5322 simplified)
    private val EMAIL_PATTERN = Pattern.compile(
        "^[a-zA-Z0-9.!#\$%&'*+/=?^_`{|}~-]+@[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?(?:\\.[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)*\$"
    )

    // Indian phone number pattern (10 digits, optionally with +91 prefix)
    private val INDIAN_PHONE_PATTERN = Pattern.compile(
        "^(\\+91[\\-\\s]?)?[6-9]\\d{9}\$"
    )

    // PAN card pattern (AAAAA0000A)
    private val PAN_PATTERN = Pattern.compile(
        "^[A-Z]{5}[0-9]{4}[A-Z]\$"
    )

    // Stock symbol pattern (alphanumeric, 1-20 chars)
    private val SYMBOL_PATTERN = Pattern.compile(
        "^[A-Z0-9&-]{1,20}\$"
    )

    /**
     * Validates an email address.
     * @return null if valid, error message if invalid
     */
    fun validateEmail(email: String): String? {
        return when {
            email.isBlank() -> "Email is required"
            email.length > 254 -> "Email is too long"
            !EMAIL_PATTERN.matcher(email).matches() -> "Invalid email format"
            else -> null
        }
    }

    /**
     * Validates an Indian phone number.
     * @return null if valid, error message if invalid
     */
    fun validatePhone(phone: String): String? {
        val cleanPhone = phone.replace(" ", "").replace("-", "")
        return when {
            cleanPhone.isBlank() -> "Phone number is required"
            !INDIAN_PHONE_PATTERN.matcher(cleanPhone).matches() -> "Invalid phone number"
            else -> null
        }
    }

    /**
     * Validates a PAN card number.
     * @return null if valid, error message if invalid
     */
    fun validatePAN(pan: String): String? {
        val cleanPAN = pan.uppercase().trim()
        return when {
            cleanPAN.isBlank() -> "PAN is required"
            cleanPAN.length != 10 -> "PAN must be 10 characters"
            !PAN_PATTERN.matcher(cleanPAN).matches() -> "Invalid PAN format (e.g., ABCDE1234F)"
            else -> null
        }
    }

    /**
     * Validates a password.
     * @return null if valid, error message if invalid
     */
    fun validatePassword(password: String): String? {
        return when {
            password.length < 8 -> "Password must be at least 8 characters"
            password.length > 128 -> "Password is too long"
            !password.any { it.isDigit() } -> "Password must contain at least one number"
            !password.any { it.isLetter() } -> "Password must contain at least one letter"
            else -> null
        }
    }

    /**
     * Validates a stock symbol.
     * @return null if valid, error message if invalid
     */
    fun validateSymbol(symbol: String): String? {
        val cleanSymbol = symbol.uppercase().trim()
        return when {
            cleanSymbol.isBlank() -> "Symbol is required"
            cleanSymbol.length > 20 -> "Symbol is too long"
            !SYMBOL_PATTERN.matcher(cleanSymbol).matches() -> "Invalid symbol format"
            else -> null
        }
    }

    /**
     * Validates a quantity value for holdings/trades.
     * @return null if valid, error message if invalid
     */
    fun validateQuantity(quantity: BigDecimal?): String? {
        return when {
            quantity == null -> "Quantity is required"
            quantity <= BigDecimal.ZERO -> "Quantity must be positive"
            quantity > BigDecimal("100000000") -> "Quantity is too large"
            quantity.scale() > 4 -> "Maximum 4 decimal places allowed"
            else -> null
        }
    }

    /**
     * Validates a price/cost value.
     * @return null if valid, error message if invalid
     */
    fun validatePrice(price: BigDecimal?, fieldName: String = "Price"): String? {
        return when {
            price == null -> "$fieldName is required"
            price <= BigDecimal.ZERO -> "$fieldName must be positive"
            price > BigDecimal("10000000") -> "$fieldName is too large"
            price.scale() > 4 -> "Maximum 4 decimal places allowed"
            else -> null
        }
    }

    /**
     * Validates a portfolio name.
     * @return null if valid, error message if invalid
     */
    fun validatePortfolioName(name: String): String? {
        return when {
            name.isBlank() -> "Portfolio name is required"
            name.length < 2 -> "Name must be at least 2 characters"
            name.length > 100 -> "Name is too long (max 100 characters)"
            name.contains("<") || name.contains(">") -> "Name contains invalid characters"
            else -> null
        }
    }

    /**
     * Validates a PIN (6 digits).
     * @return null if valid, error message if invalid
     */
    fun validatePIN(pin: String): String? {
        return when {
            pin.length != Constants.App.PIN_LENGTH -> "PIN must be ${Constants.App.PIN_LENGTH} digits"
            !pin.all { it.isDigit() } -> "PIN must contain only digits"
            pin.toSet().size == 1 -> "PIN cannot be all same digits"
            isSequentialPIN(pin) -> "PIN cannot be sequential (e.g., 123456)"
            else -> null
        }
    }

    /**
     * Validates an OTP code (6 digits).
     * @return null if valid, error message if invalid
     */
    fun validateOTP(otp: String): String? {
        return when {
            otp.length != 6 -> "OTP must be 6 digits"
            !otp.all { it.isDigit() } -> "OTP must contain only digits"
            else -> null
        }
    }

    /**
     * Validates CSV content for import.
     * @return null if valid, error message if invalid
     */
    fun validateCSVContent(content: String, maxSizeBytes: Int = 5 * 1024 * 1024): String? {
        return when {
            content.isBlank() -> "CSV content is empty"
            content.toByteArray().size > maxSizeBytes -> "File is too large (max 5MB)"
            !content.contains(",") && !content.contains("\t") -> "Invalid CSV format"
            content.lines().size < 2 -> "CSV must have at least a header and one data row"
            content.lines().size > 10000 -> "Too many rows (max 10,000)"
            else -> null
        }
    }

    private fun isSequentialPIN(pin: String): Boolean {
        val ascending = "0123456789"
        val descending = "9876543210"
        return ascending.contains(pin) || descending.contains(pin)
    }

    /**
     * Result class for validation.
     */
    sealed class ValidationResult {
        object Valid : ValidationResult()
        data class Invalid(val message: String) : ValidationResult()
    }

    /**
     * Batch validation helper.
     */
    fun validate(vararg validations: Pair<String, () -> String?>): ValidationResult {
        for ((_, validator) in validations) {
            val error = validator()
            if (error != null) {
                return ValidationResult.Invalid(error)
            }
        }
        return ValidationResult.Valid
    }
}
