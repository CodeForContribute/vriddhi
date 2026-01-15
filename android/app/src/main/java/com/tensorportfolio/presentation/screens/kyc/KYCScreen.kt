package com.tensorportfolio.presentation.screens.kyc

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import org.koin.androidx.compose.koinViewModel

enum class KYCStep(val stepNumber: Int, val title: String, val description: String) {
    EMAIL(1, "Email", "Step 1: Verify your email address"),
    PHONE(2, "Phone", "Step 2: Verify your phone number"),
    PAN(3, "PAN", "Step 3: Verify your PAN card"),
    COMPLETE(4, "Done", "Verification complete!")
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun KYCScreen(
    viewModel: KYCViewModel = koinViewModel(),
    onComplete: () -> Unit = {},
    onBack: () -> Unit = {}
) {
    val uiState by viewModel.uiState.collectAsState()

    LaunchedEffect(Unit) {
        viewModel.loadKYCStatus()
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Verify Identity") },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.Default.Close, contentDescription = "Close")
                    }
                }
            )
        }
    ) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
        ) {
            // Progress Header
            KYCProgressHeader(currentStep = uiState.currentStep)

            // Content
            Column(
                modifier = Modifier
                    .weight(1f)
                    .verticalScroll(rememberScrollState())
                    .padding(20.dp)
            ) {
                when (uiState.currentStep) {
                    KYCStep.EMAIL -> EmailVerificationStep(viewModel = viewModel)
                    KYCStep.PHONE -> PhoneVerificationStep(viewModel = viewModel)
                    KYCStep.PAN -> PANVerificationStep(viewModel = viewModel)
                    KYCStep.COMPLETE -> KYCCompleteStep(onContinue = onComplete)
                }
            }
        }
    }

    // Error Dialog
    uiState.errorMessage?.let { error ->
        AlertDialog(
            onDismissRequest = { viewModel.clearError() },
            title = { Text("Error") },
            text = { Text(error) },
            confirmButton = {
                TextButton(onClick = { viewModel.clearError() }) {
                    Text("OK")
                }
            }
        )
    }
}

@Composable
private fun KYCProgressHeader(currentStep: KYCStep) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .background(MaterialTheme.colorScheme.surface)
            .padding(16.dp),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.Center,
            verticalAlignment = Alignment.CenterVertically
        ) {
            KYCStep.entries.dropLast(1).forEachIndexed { index, step ->
                StepIndicator(
                    step = step,
                    isActive = step == currentStep,
                    isCompleted = step.stepNumber < currentStep.stepNumber
                )
                if (index < 2) {
                    StepConnector(isCompleted = step.stepNumber < currentStep.stepNumber)
                }
            }
        }

        Spacer(modifier = Modifier.height(12.dp))

        Text(
            text = currentStep.description,
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
    }
}

@Composable
private fun StepIndicator(
    step: KYCStep,
    isActive: Boolean,
    isCompleted: Boolean
) {
    val backgroundColor = when {
        isCompleted -> Color(0xFF22C55E)
        isActive -> MaterialTheme.colorScheme.primary
        else -> MaterialTheme.colorScheme.surfaceVariant
    }

    Column(
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Box(
            modifier = Modifier
                .size(36.dp)
                .clip(CircleShape)
                .background(backgroundColor),
            contentAlignment = Alignment.Center
        ) {
            if (isCompleted) {
                Icon(
                    Icons.Default.Check,
                    contentDescription = null,
                    tint = Color.White,
                    modifier = Modifier.size(20.dp)
                )
            } else {
                Text(
                    text = "${step.stepNumber}",
                    style = MaterialTheme.typography.labelMedium,
                    fontWeight = FontWeight.Bold,
                    color = Color.White
                )
            }
        }

        Spacer(modifier = Modifier.height(4.dp))

        Text(
            text = step.title,
            style = MaterialTheme.typography.labelSmall,
            color = if (isActive) MaterialTheme.colorScheme.onSurface
            else MaterialTheme.colorScheme.onSurfaceVariant
        )
    }
}

@Composable
private fun RowScope.StepConnector(isCompleted: Boolean) {
    Box(
        modifier = Modifier
            .weight(1f)
            .height(3.dp)
            .padding(horizontal = 8.dp)
            .offset(y = (-10).dp)
            .background(
                if (isCompleted) Color(0xFF22C55E)
                else MaterialTheme.colorScheme.surfaceVariant
            )
    )
}

@Composable
private fun EmailVerificationStep(viewModel: KYCViewModel) {
    val uiState by viewModel.uiState.collectAsState()
    var email by remember { mutableStateOf("") }
    var otp by remember { mutableStateOf("") }
    var otpSent by remember { mutableStateOf(false) }

    Column(verticalArrangement = Arrangement.spacedBy(20.dp)) {
        // Header
        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(
                text = "Verify Your Email",
                style = MaterialTheme.typography.headlineSmall,
                fontWeight = FontWeight.Bold
            )
            Text(
                text = "We'll send you a 6-digit code to verify your email address",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }

        // Email Input
        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(
                text = "Email Address",
                style = MaterialTheme.typography.labelMedium,
                fontWeight = FontWeight.Medium
            )
            OutlinedTextField(
                value = email,
                onValueChange = { email = it },
                modifier = Modifier.fillMaxWidth(),
                placeholder = { Text("your@email.com") },
                leadingIcon = { Icon(Icons.Default.Email, contentDescription = null) },
                enabled = !otpSent,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email),
                singleLine = true,
                shape = RoundedCornerShape(12.dp)
            )
        }

        // OTP Input
        if (otpSent) {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween
                ) {
                    Text(
                        text = "Enter OTP",
                        style = MaterialTheme.typography.labelMedium,
                        fontWeight = FontWeight.Medium
                    )
                    TextButton(
                        onClick = { viewModel.sendEmailOTP(email) },
                        enabled = !uiState.isLoading
                    ) {
                        Text("Resend")
                    }
                }
                OTPInputField(
                    otp = otp,
                    onOtpChange = { otp = it }
                )
            }
        }

        Spacer(modifier = Modifier.weight(1f))

        // Action Button
        Button(
            onClick = {
                if (otpSent) {
                    viewModel.verifyEmailOTP(email, otp)
                } else {
                    viewModel.sendEmailOTP(email)
                    otpSent = true
                }
            },
            modifier = Modifier.fillMaxWidth(),
            enabled = if (otpSent) otp.length == 6 else email.contains("@"),
            shape = RoundedCornerShape(12.dp)
        ) {
            if (uiState.isLoading) {
                CircularProgressIndicator(
                    modifier = Modifier.size(24.dp),
                    color = MaterialTheme.colorScheme.onPrimary
                )
            } else {
                Text(
                    text = if (otpSent) "Verify Email" else "Send OTP",
                    style = MaterialTheme.typography.labelLarge
                )
            }
        }
    }
}

@Composable
private fun PhoneVerificationStep(viewModel: KYCViewModel) {
    val uiState by viewModel.uiState.collectAsState()
    var phone by remember { mutableStateOf("") }
    var otp by remember { mutableStateOf("") }
    var otpSent by remember { mutableStateOf(false) }

    Column(verticalArrangement = Arrangement.spacedBy(20.dp)) {
        // Header
        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(
                text = "Verify Your Phone",
                style = MaterialTheme.typography.headlineSmall,
                fontWeight = FontWeight.Bold
            )
            Text(
                text = "Enter your Indian mobile number to receive a verification code",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }

        // Phone Input
        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(
                text = "Mobile Number",
                style = MaterialTheme.typography.labelMedium,
                fontWeight = FontWeight.Medium
            )
            OutlinedTextField(
                value = phone,
                onValueChange = { if (it.length <= 10) phone = it.filter { c -> c.isDigit() } },
                modifier = Modifier.fillMaxWidth(),
                placeholder = { Text("9876543210") },
                prefix = { Text("+91  ") },
                leadingIcon = { Icon(Icons.Default.Phone, contentDescription = null) },
                enabled = !otpSent,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Phone),
                singleLine = true,
                shape = RoundedCornerShape(12.dp)
            )
        }

        // OTP Input
        if (otpSent) {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween
                ) {
                    Text(
                        text = "Enter OTP",
                        style = MaterialTheme.typography.labelMedium,
                        fontWeight = FontWeight.Medium
                    )
                    TextButton(
                        onClick = { viewModel.sendPhoneOTP(phone) },
                        enabled = !uiState.isLoading
                    ) {
                        Text("Resend")
                    }
                }
                OTPInputField(
                    otp = otp,
                    onOtpChange = { otp = it }
                )
            }
        }

        Spacer(modifier = Modifier.weight(1f))

        // Action Button
        Button(
            onClick = {
                if (otpSent) {
                    viewModel.verifyPhoneOTP(phone, otp)
                } else {
                    viewModel.sendPhoneOTP(phone)
                    otpSent = true
                }
            },
            modifier = Modifier.fillMaxWidth(),
            enabled = if (otpSent) otp.length == 6 else phone.length == 10,
            shape = RoundedCornerShape(12.dp)
        ) {
            if (uiState.isLoading) {
                CircularProgressIndicator(
                    modifier = Modifier.size(24.dp),
                    color = MaterialTheme.colorScheme.onPrimary
                )
            } else {
                Text(
                    text = if (otpSent) "Verify Phone" else "Send OTP",
                    style = MaterialTheme.typography.labelLarge
                )
            }
        }
    }
}

@Composable
private fun PANVerificationStep(viewModel: KYCViewModel) {
    val uiState by viewModel.uiState.collectAsState()
    var pan by remember { mutableStateOf("") }

    val isValidPAN = pan.matches(Regex("^[A-Z]{5}[0-9]{4}[A-Z]{1}$"))

    Column(verticalArrangement = Arrangement.spacedBy(20.dp)) {
        // Header
        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(
                text = "Verify PAN Card",
                style = MaterialTheme.typography.headlineSmall,
                fontWeight = FontWeight.Bold
            )
            Text(
                text = "Enter your PAN number for tax compliance and trading eligibility",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }

        // PAN Input
        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(
                text = "PAN Number",
                style = MaterialTheme.typography.labelMedium,
                fontWeight = FontWeight.Medium
            )
            OutlinedTextField(
                value = pan,
                onValueChange = { if (it.length <= 10) pan = it.uppercase() },
                modifier = Modifier.fillMaxWidth(),
                placeholder = { Text("ABCDE1234F") },
                leadingIcon = { Icon(Icons.Default.CreditCard, contentDescription = null) },
                isError = pan.isNotEmpty() && !isValidPAN,
                supportingText = {
                    if (pan.isNotEmpty() && !isValidPAN) {
                        Text("Format: ABCDE1234F")
                    }
                },
                singleLine = true,
                shape = RoundedCornerShape(12.dp)
            )
        }

        // Security Info Card
        Card(
            colors = CardDefaults.cardColors(
                containerColor = Color(0xFF22C55E).copy(alpha = 0.1f)
            ),
            shape = RoundedCornerShape(12.dp)
        ) {
            Column(
                modifier = Modifier.padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                Row(
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Icon(
                        Icons.Default.Lock,
                        contentDescription = null,
                        tint = Color(0xFF22C55E)
                    )
                    Text(
                        text = "Your data is secure",
                        style = MaterialTheme.typography.bodyMedium,
                        fontWeight = FontWeight.Medium
                    )
                }
                Text(
                    text = "We verify your PAN format locally. Your PAN details are encrypted and used only for tax calculations and regulatory compliance.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        }

        Spacer(modifier = Modifier.weight(1f))

        // Action Button
        Button(
            onClick = { viewModel.verifyPAN(pan) },
            modifier = Modifier.fillMaxWidth(),
            enabled = isValidPAN && !uiState.isLoading,
            shape = RoundedCornerShape(12.dp)
        ) {
            if (uiState.isLoading) {
                CircularProgressIndicator(
                    modifier = Modifier.size(24.dp),
                    color = MaterialTheme.colorScheme.onPrimary
                )
            } else {
                Text(
                    text = "Verify PAN",
                    style = MaterialTheme.typography.labelLarge
                )
            }
        }
    }
}

@Composable
private fun KYCCompleteStep(onContinue: () -> Unit) {
    Column(
        modifier = Modifier.fillMaxWidth(),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(32.dp)
    ) {
        Spacer(modifier = Modifier.weight(1f))

        // Success Icon
        Box(
            modifier = Modifier
                .size(120.dp)
                .clip(CircleShape)
                .background(Color(0xFF22C55E).copy(alpha = 0.15f)),
            contentAlignment = Alignment.Center
        ) {
            Icon(
                Icons.Default.VerifiedUser,
                contentDescription = null,
                modifier = Modifier.size(60.dp),
                tint = Color(0xFF22C55E)
            )
        }

        // Text
        Column(
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Text(
                text = "Verification Complete!",
                style = MaterialTheme.typography.headlineSmall,
                fontWeight = FontWeight.Bold
            )
            Text(
                text = "Your identity has been verified. You can now trade and access all features.",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                textAlign = TextAlign.Center
            )
        }

        // Summary Card
        Card(
            shape = RoundedCornerShape(12.dp)
        ) {
            Column(
                modifier = Modifier.padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                KYCStatusRow(
                    icon = Icons.Default.Email,
                    title = "Email",
                    status = "Verified",
                    isVerified = true
                )
                HorizontalDivider()
                KYCStatusRow(
                    icon = Icons.Default.Phone,
                    title = "Phone",
                    status = "Verified",
                    isVerified = true
                )
                HorizontalDivider()
                KYCStatusRow(
                    icon = Icons.Default.CreditCard,
                    title = "PAN",
                    status = "Verified",
                    isVerified = true
                )
            }
        }

        Spacer(modifier = Modifier.weight(1f))

        // Continue Button
        Button(
            onClick = onContinue,
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(12.dp)
        ) {
            Text(
                text = "Continue to App",
                style = MaterialTheme.typography.labelLarge
            )
        }
    }
}

@Composable
private fun KYCStatusRow(
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    title: String,
    status: String,
    isVerified: Boolean
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically
    ) {
        Row(
            horizontalArrangement = Arrangement.spacedBy(12.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Icon(
                icon,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.primary
            )
            Text(
                text = title,
                style = MaterialTheme.typography.bodyMedium
            )
        }
        Row(
            horizontalArrangement = Arrangement.spacedBy(4.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            if (isVerified) {
                Icon(
                    Icons.Default.CheckCircle,
                    contentDescription = null,
                    tint = Color(0xFF22C55E),
                    modifier = Modifier.size(18.dp)
                )
            }
            Text(
                text = status,
                style = MaterialTheme.typography.bodyMedium,
                color = if (isVerified) Color(0xFF22C55E)
                else MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
    }
}

@Composable
private fun OTPInputField(
    otp: String,
    onOtpChange: (String) -> Unit
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        repeat(6) { index ->
            OutlinedTextField(
                value = if (index < otp.length) otp[index].toString() else "",
                onValueChange = { value ->
                    if (value.length <= 1 && value.all { it.isDigit() }) {
                        val newOtp = StringBuilder(otp)
                        if (value.isNotEmpty()) {
                            if (index < otp.length) {
                                newOtp.setCharAt(index, value[0])
                            } else {
                                newOtp.append(value)
                            }
                        }
                        onOtpChange(newOtp.toString().take(6))
                    }
                },
                modifier = Modifier
                    .weight(1f)
                    .aspectRatio(0.85f),
                textStyle = MaterialTheme.typography.headlineSmall.copy(
                    textAlign = TextAlign.Center,
                    fontWeight = FontWeight.Bold
                ),
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                singleLine = true,
                shape = RoundedCornerShape(8.dp)
            )
        }
    }
}
