package com.tensorportfolio.presentation.screens.kyc

import androidx.compose.animation.*
import androidx.compose.animation.core.*
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.blur
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.scale
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.tensorportfolio.presentation.components.charts.CountdownRing
import com.tensorportfolio.presentation.components.common.GlassmorphismCard
import com.tensorportfolio.presentation.components.common.GradientButton
import com.tensorportfolio.presentation.components.common.HorizontalDivider
import com.tensorportfolio.presentation.components.common.PremiumTextField
import com.tensorportfolio.presentation.components.inputs.OTPInput
import com.tensorportfolio.presentation.theme.TensorGradients
import kotlinx.coroutines.delay
import org.koin.androidx.compose.koinViewModel

enum class KYCStep(val stepNumber: Int, val title: String, val description: String, val icon: ImageVector) {
    EMAIL(1, "Email", "Verify your email address", Icons.Default.Email),
    PHONE(2, "Phone", "Verify your phone number", Icons.Default.Phone),
    PAN(3, "PAN", "Verify your PAN card", Icons.Default.CreditCard),
    COMPLETE(4, "Done", "Verification complete!", Icons.Default.CheckCircle)
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun KYCScreen(
    viewModel: KYCViewModel = koinViewModel(),
    onComplete: () -> Unit = {},
    onBack: () -> Unit = {}
) {
    val uiState by viewModel.uiState.collectAsState()

    // Background animation
    val infiniteTransition = rememberInfiniteTransition(label = "background")
    val gradientOffset by infiniteTransition.animateFloat(
        initialValue = 0f,
        targetValue = 1000f,
        animationSpec = infiniteRepeatable(
            animation = tween(15000, easing = LinearEasing),
            repeatMode = RepeatMode.Reverse
        ),
        label = "gradient"
    )

    LaunchedEffect(Unit) {
        viewModel.loadKYCStatus()
    }

    Box(
        modifier = Modifier
            .fillMaxSize()
            .background(
                brush = Brush.linearGradient(
                    colors = listOf(
                        Color(0xFF059669),
                        Color(0xFF10B981),
                        Color(0xFF0D9488)
                    ),
                    start = Offset(gradientOffset, 0f),
                    end = Offset(1500f - gradientOffset, 2000f)
                )
            )
    ) {
        // Background decorations
        KYCBackgroundDecor(gradientOffset)

        Column(
            modifier = Modifier.fillMaxSize()
        ) {
            // Custom Top Bar
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 8.dp, vertical = 8.dp),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                IconButton(onClick = onBack) {
                    Icon(
                        imageVector = Icons.AutoMirrored.Filled.ArrowBack,
                        contentDescription = "Back",
                        tint = Color.White
                    )
                }
                Text(
                    text = "Verify Identity",
                    style = MaterialTheme.typography.titleLarge,
                    fontWeight = FontWeight.Bold,
                    color = Color.White
                )
                // Placeholder for symmetry
                Box(modifier = Modifier.size(48.dp))
            }

            // Progress Header
            KYCProgressHeader(currentStep = uiState.currentStep)

            // Content
            Column(
                modifier = Modifier
                    .weight(1f)
                    .verticalScroll(rememberScrollState())
                    .padding(20.dp)
            ) {
                GlassmorphismCard(
                    modifier = Modifier.fillMaxWidth(),
                    cornerRadius = 28.dp,
                    backgroundColor = Color.White.copy(alpha = 0.15f),
                    borderColor = Color.White.copy(alpha = 0.25f)
                ) {
                    Column(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(24.dp)
                    ) {
                        AnimatedContent(
                            targetState = uiState.currentStep,
                            transitionSpec = {
                                if (targetState.stepNumber > initialState.stepNumber) {
                                    slideInHorizontally { it } + fadeIn() togetherWith
                                    slideOutHorizontally { -it } + fadeOut()
                                } else {
                                    slideInHorizontally { -it } + fadeIn() togetherWith
                                    slideOutHorizontally { it } + fadeOut()
                                }
                            },
                            label = "stepContent"
                        ) { step ->
                            when (step) {
                                KYCStep.EMAIL -> EmailVerificationStep(viewModel = viewModel)
                                KYCStep.PHONE -> PhoneVerificationStep(viewModel = viewModel)
                                KYCStep.PAN -> PANVerificationStep(viewModel = viewModel)
                                KYCStep.COMPLETE -> KYCCompleteStep(onContinue = onComplete)
                            }
                        }
                    }
                }

                Spacer(modifier = Modifier.height(24.dp))

                // Security Trust Badges
                SecurityTrustBadges()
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
private fun KYCBackgroundDecor(gradientOffset: Float) {
    Box(modifier = Modifier.fillMaxSize()) {
        Box(
            modifier = Modifier
                .size(300.dp)
                .offset(x = (-80).dp + (gradientOffset / 20).dp, y = 100.dp)
                .blur(80.dp)
                .background(Color(0xFF34D399).copy(alpha = 0.3f), CircleShape)
        )
        Box(
            modifier = Modifier
                .size(220.dp)
                .offset(x = 200.dp - (gradientOffset / 25).dp, y = 400.dp)
                .blur(70.dp)
                .background(Color(0xFF06B6D4).copy(alpha = 0.25f), CircleShape)
        )
    }
}

@Composable
private fun KYCProgressHeader(currentStep: KYCStep) {
    val steps = KYCStep.entries.dropLast(1)

    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 24.dp, vertical = 16.dp),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.Center,
            verticalAlignment = Alignment.CenterVertically
        ) {
            steps.forEachIndexed { index, step ->
                val isActive = step == currentStep
                val isCompleted = step.stepNumber < currentStep.stepNumber

                val scale by animateFloatAsState(
                    targetValue = if (isActive) 1.1f else 1f,
                    animationSpec = spring(dampingRatio = Spring.DampingRatioMediumBouncy),
                    label = "scale"
                )

                Column(
                    horizontalAlignment = Alignment.CenterHorizontally
                ) {
                    Box(
                        modifier = Modifier
                            .scale(scale)
                            .size(48.dp)
                            .clip(CircleShape)
                            .background(
                                when {
                                    isCompleted -> Color.White
                                    isActive -> Color.White.copy(alpha = 0.25f)
                                    else -> Color.White.copy(alpha = 0.1f)
                                }
                            )
                            .border(
                                width = if (isActive) 2.dp else 1.dp,
                                color = if (isActive || isCompleted) Color.White else Color.White.copy(alpha = 0.3f),
                                shape = CircleShape
                            ),
                        contentAlignment = Alignment.Center
                    ) {
                        if (isCompleted) {
                            Icon(
                                imageVector = Icons.Default.Check,
                                contentDescription = null,
                                tint = Color(0xFF059669),
                                modifier = Modifier.size(24.dp)
                            )
                        } else {
                            Icon(
                                imageVector = step.icon,
                                contentDescription = null,
                                tint = if (isActive) Color.White else Color.White.copy(alpha = 0.5f),
                                modifier = Modifier.size(22.dp)
                            )
                        }
                    }

                    Spacer(modifier = Modifier.height(8.dp))

                    Text(
                        text = step.title,
                        style = MaterialTheme.typography.labelMedium,
                        fontWeight = if (isActive) FontWeight.SemiBold else FontWeight.Normal,
                        color = if (isActive || isCompleted) Color.White else Color.White.copy(alpha = 0.6f)
                    )
                }

                if (index < steps.size - 1) {
                    val lineProgress by animateFloatAsState(
                        targetValue = if (step.stepNumber < currentStep.stepNumber) 1f else 0f,
                        animationSpec = tween(400),
                        label = "lineProgress"
                    )

                    Box(
                        modifier = Modifier
                            .width(48.dp)
                            .height(3.dp)
                            .padding(horizontal = 4.dp)
                            .offset(y = (-12).dp)
                            .clip(RoundedCornerShape(1.5.dp))
                            .background(Color.White.copy(alpha = 0.2f))
                    ) {
                        Box(
                            modifier = Modifier
                                .fillMaxHeight()
                                .fillMaxWidth(lineProgress)
                                .background(Color.White, RoundedCornerShape(1.5.dp))
                        )
                    }
                }
            }
        }

        Spacer(modifier = Modifier.height(12.dp))

        Text(
            text = currentStep.description,
            style = MaterialTheme.typography.bodyMedium,
            color = Color.White.copy(alpha = 0.8f)
        )
    }
}

@Composable
private fun EmailVerificationStep(viewModel: KYCViewModel) {
    val uiState by viewModel.uiState.collectAsState()
    var email by remember { mutableStateOf("") }
    var otp by remember { mutableStateOf("") }
    var otpSent by remember { mutableStateOf(false) }
    var timeRemaining by remember { mutableIntStateOf(120) }

    LaunchedEffect(otpSent) {
        if (otpSent && timeRemaining > 0) {
            while (timeRemaining > 0) {
                delay(1000)
                timeRemaining--
            }
        }
    }

    Column(
        modifier = Modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(20.dp)
    ) {
        // Header
        Column {
            Text(
                text = "Verify Your Email",
                style = MaterialTheme.typography.headlineSmall,
                fontWeight = FontWeight.Bold,
                color = Color.White
            )
            Text(
                text = "We'll send you a 6-digit code to verify your email address",
                style = MaterialTheme.typography.bodyMedium,
                color = Color.White.copy(alpha = 0.7f)
            )
        }

        if (!otpSent) {
            // Email Input
            PremiumTextField(
                value = email,
                onValueChange = { email = it },
                label = "Email Address",
                placeholder = "your@email.com",
                leadingIcon = Icons.Default.Email,
                backgroundColor = Color.White.copy(alpha = 0.12f),
                focusedBorderColor = Color.White.copy(alpha = 0.5f),
                unfocusedBorderColor = Color.White.copy(alpha = 0.2f),
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email)
            )

            GradientButton(
                text = "Send OTP",
                onClick = {
                    viewModel.sendEmailOTP(email)
                    otpSent = true
                    timeRemaining = 120
                },
                modifier = Modifier.fillMaxWidth(),
                enabled = email.contains("@") && !uiState.isLoading,
                loading = uiState.isLoading,
                gradientColors = listOf(Color.White, Color.White.copy(alpha = 0.9f))
            )
        } else {
            // OTP Section
            Column(
                modifier = Modifier.fillMaxWidth(),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(24.dp)
            ) {
                Text(
                    text = "Enter the 6-digit code sent to",
                    style = MaterialTheme.typography.bodyMedium,
                    color = Color.White.copy(alpha = 0.8f)
                )
                Text(
                    text = email,
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold,
                    color = Color.White
                )

                // OTP Input
                OTPInput(
                    value = otp,
                    onValueChange = { otp = it },
                    onComplete = { viewModel.verifyEmailOTP(email, it) }
                )

                // Timer
                if (timeRemaining > 0) {
                    CountdownRing(
                        timeRemaining = timeRemaining,
                        totalTime = 120,
                        progressColor = Color.White
                    )
                } else {
                    TextButton(
                        onClick = {
                            viewModel.sendEmailOTP(email)
                            timeRemaining = 120
                        }
                    ) {
                        Text(
                            text = "Resend OTP",
                            color = Color.White,
                            fontWeight = FontWeight.SemiBold
                        )
                    }
                }

                GradientButton(
                    text = "Verify Email",
                    onClick = { viewModel.verifyEmailOTP(email, otp) },
                    modifier = Modifier.fillMaxWidth(),
                    enabled = otp.length == 6 && !uiState.isLoading,
                    loading = uiState.isLoading,
                    gradientColors = listOf(Color.White, Color.White.copy(alpha = 0.9f))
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
    var timeRemaining by remember { mutableIntStateOf(120) }

    LaunchedEffect(otpSent) {
        if (otpSent && timeRemaining > 0) {
            while (timeRemaining > 0) {
                delay(1000)
                timeRemaining--
            }
        }
    }

    Column(
        modifier = Modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(20.dp)
    ) {
        // Header
        Column {
            Text(
                text = "Verify Your Phone",
                style = MaterialTheme.typography.headlineSmall,
                fontWeight = FontWeight.Bold,
                color = Color.White
            )
            Text(
                text = "Enter your Indian mobile number to receive a verification code",
                style = MaterialTheme.typography.bodyMedium,
                color = Color.White.copy(alpha = 0.7f)
            )
        }

        if (!otpSent) {
            // Phone Input
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(12.dp),
                verticalAlignment = Alignment.Bottom
            ) {
                Surface(
                    modifier = Modifier
                        .height(56.dp)
                        .width(72.dp),
                    shape = RoundedCornerShape(16.dp),
                    color = Color.White.copy(alpha = 0.12f)
                ) {
                    Box(
                        contentAlignment = Alignment.Center
                    ) {
                        Text(
                            text = "+91",
                            style = MaterialTheme.typography.bodyLarge,
                            fontWeight = FontWeight.SemiBold,
                            color = Color.White
                        )
                    }
                }

                PremiumTextField(
                    value = phone,
                    onValueChange = { if (it.length <= 10) phone = it.filter { c -> c.isDigit() } },
                    modifier = Modifier.weight(1f),
                    placeholder = "9876543210",
                    leadingIcon = Icons.Default.Phone,
                    backgroundColor = Color.White.copy(alpha = 0.12f),
                    focusedBorderColor = Color.White.copy(alpha = 0.5f),
                    unfocusedBorderColor = Color.White.copy(alpha = 0.2f),
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Phone)
                )
            }

            GradientButton(
                text = "Send OTP",
                onClick = {
                    viewModel.sendPhoneOTP(phone)
                    otpSent = true
                    timeRemaining = 120
                },
                modifier = Modifier.fillMaxWidth(),
                enabled = phone.length == 10 && !uiState.isLoading,
                loading = uiState.isLoading,
                gradientColors = listOf(Color.White, Color.White.copy(alpha = 0.9f))
            )
        } else {
            // OTP Section
            Column(
                modifier = Modifier.fillMaxWidth(),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(24.dp)
            ) {
                Text(
                    text = "Enter the 6-digit code sent to",
                    style = MaterialTheme.typography.bodyMedium,
                    color = Color.White.copy(alpha = 0.8f)
                )
                Text(
                    text = "+91 $phone",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold,
                    color = Color.White
                )

                // OTP Input
                OTPInput(
                    value = otp,
                    onValueChange = { otp = it },
                    onComplete = { viewModel.verifyPhoneOTP(phone, it) }
                )

                // Timer
                if (timeRemaining > 0) {
                    CountdownRing(
                        timeRemaining = timeRemaining,
                        totalTime = 120,
                        progressColor = Color.White
                    )
                } else {
                    TextButton(
                        onClick = {
                            viewModel.sendPhoneOTP(phone)
                            timeRemaining = 120
                        }
                    ) {
                        Text(
                            text = "Resend OTP",
                            color = Color.White,
                            fontWeight = FontWeight.SemiBold
                        )
                    }
                }

                GradientButton(
                    text = "Verify Phone",
                    onClick = { viewModel.verifyPhoneOTP(phone, otp) },
                    modifier = Modifier.fillMaxWidth(),
                    enabled = otp.length == 6 && !uiState.isLoading,
                    loading = uiState.isLoading,
                    gradientColors = listOf(Color.White, Color.White.copy(alpha = 0.9f))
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

    Column(
        modifier = Modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(20.dp)
    ) {
        // Header
        Column {
            Text(
                text = "Verify PAN Card",
                style = MaterialTheme.typography.headlineSmall,
                fontWeight = FontWeight.Bold,
                color = Color.White
            )
            Text(
                text = "Enter your PAN number for tax compliance and trading eligibility",
                style = MaterialTheme.typography.bodyMedium,
                color = Color.White.copy(alpha = 0.7f)
            )
        }

        // PAN Input
        PremiumTextField(
            value = pan,
            onValueChange = { if (it.length <= 10) pan = it.uppercase() },
            label = "PAN Number",
            placeholder = "ABCDE1234F",
            leadingIcon = Icons.Default.CreditCard,
            isError = pan.isNotEmpty() && pan.length == 10 && !isValidPAN,
            errorMessage = if (pan.isNotEmpty() && pan.length == 10 && !isValidPAN)
                          "Invalid PAN format" else null,
            backgroundColor = Color.White.copy(alpha = 0.12f),
            focusedBorderColor = Color.White.copy(alpha = 0.5f),
            unfocusedBorderColor = Color.White.copy(alpha = 0.2f)
        )

        // PAN Format Help
        Surface(
            shape = RoundedCornerShape(12.dp),
            color = Color.White.copy(alpha = 0.1f)
        ) {
            Row(
                modifier = Modifier.padding(16.dp),
                horizontalArrangement = Arrangement.spacedBy(12.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Icon(
                    imageVector = Icons.Default.Info,
                    contentDescription = null,
                    tint = Color.White.copy(alpha = 0.7f),
                    modifier = Modifier.size(20.dp)
                )
                Text(
                    text = "PAN format: 5 letters, 4 digits, 1 letter (e.g., ABCDE1234F)",
                    style = MaterialTheme.typography.bodySmall,
                    color = Color.White.copy(alpha = 0.7f)
                )
            }
        }

        // Security Card
        Surface(
            shape = RoundedCornerShape(16.dp),
            color = Color.White.copy(alpha = 0.1f)
        ) {
            Column(
                modifier = Modifier.padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                Row(
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Icon(
                        imageVector = Icons.Default.Shield,
                        contentDescription = null,
                        tint = Color.White,
                        modifier = Modifier.size(24.dp)
                    )
                    Text(
                        text = "Your data is secure",
                        style = MaterialTheme.typography.titleSmall,
                        fontWeight = FontWeight.SemiBold,
                        color = Color.White
                    )
                }
                Text(
                    text = "Your PAN details are encrypted with 256-bit SSL and used only for tax calculations and regulatory compliance. We never share your personal information.",
                    style = MaterialTheme.typography.bodySmall,
                    color = Color.White.copy(alpha = 0.7f)
                )
            }
        }

        Spacer(modifier = Modifier.height(8.dp))

        GradientButton(
            text = "Verify PAN",
            onClick = { viewModel.verifyPAN(pan) },
            modifier = Modifier.fillMaxWidth(),
            enabled = isValidPAN && !uiState.isLoading,
            loading = uiState.isLoading,
            gradientColors = listOf(Color.White, Color.White.copy(alpha = 0.9f))
        )
    }
}

@Composable
private fun KYCCompleteStep(onContinue: () -> Unit) {
    val infiniteTransition = rememberInfiniteTransition(label = "success")
    val scale by infiniteTransition.animateFloat(
        initialValue = 1f,
        targetValue = 1.05f,
        animationSpec = infiniteRepeatable(
            animation = tween(1000, easing = FastOutSlowInEasing),
            repeatMode = RepeatMode.Reverse
        ),
        label = "scale"
    )

    Column(
        modifier = Modifier.fillMaxWidth(),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(24.dp)
    ) {
        Spacer(modifier = Modifier.height(16.dp))

        // Success Icon with animation
        Box(
            modifier = Modifier
                .scale(scale)
                .size(120.dp)
                .clip(CircleShape)
                .background(Color.White.copy(alpha = 0.2f)),
            contentAlignment = Alignment.Center
        ) {
            Icon(
                imageVector = Icons.Default.Verified,
                contentDescription = null,
                modifier = Modifier.size(64.dp),
                tint = Color.White
            )
        }

        // Success Text
        Column(
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Text(
                text = "Verification Complete!",
                style = MaterialTheme.typography.headlineSmall,
                fontWeight = FontWeight.Bold,
                color = Color.White
            )
            Text(
                text = "Your identity has been verified. You can now trade and access all features.",
                style = MaterialTheme.typography.bodyMedium,
                color = Color.White.copy(alpha = 0.8f),
                textAlign = TextAlign.Center
            )
        }

        // Summary Card
        Surface(
            shape = RoundedCornerShape(16.dp),
            color = Color.White.copy(alpha = 0.15f)
        ) {
            Column(
                modifier = Modifier.padding(20.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp)
            ) {
                VerificationStatusRow(
                    icon = Icons.Default.Email,
                    title = "Email",
                    status = "Verified",
                    isVerified = true
                )
                HorizontalDivider(color = Color.White.copy(alpha = 0.1f))
                VerificationStatusRow(
                    icon = Icons.Default.Phone,
                    title = "Phone",
                    status = "Verified",
                    isVerified = true
                )
                HorizontalDivider(color = Color.White.copy(alpha = 0.1f))
                VerificationStatusRow(
                    icon = Icons.Default.CreditCard,
                    title = "PAN",
                    status = "Verified",
                    isVerified = true
                )
            }
        }

        Spacer(modifier = Modifier.height(8.dp))

        GradientButton(
            text = "Continue to App",
            onClick = onContinue,
            modifier = Modifier.fillMaxWidth(),
            gradientColors = listOf(Color.White, Color.White.copy(alpha = 0.9f)),
            icon = Icons.Default.ArrowForward
        )
    }
}

@Composable
private fun VerificationStatusRow(
    icon: ImageVector,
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
            Box(
                modifier = Modifier
                    .size(40.dp)
                    .clip(CircleShape)
                    .background(Color.White.copy(alpha = 0.1f)),
                contentAlignment = Alignment.Center
            ) {
                Icon(
                    imageVector = icon,
                    contentDescription = null,
                    tint = Color.White,
                    modifier = Modifier.size(20.dp)
                )
            }
            Text(
                text = title,
                style = MaterialTheme.typography.bodyLarge,
                color = Color.White
            )
        }
        Row(
            horizontalArrangement = Arrangement.spacedBy(6.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Icon(
                imageVector = Icons.Default.CheckCircle,
                contentDescription = null,
                tint = Color.White,
                modifier = Modifier.size(18.dp)
            )
            Text(
                text = status,
                style = MaterialTheme.typography.bodyMedium,
                fontWeight = FontWeight.SemiBold,
                color = Color.White
            )
        }
    }
}

@Composable
private fun SecurityTrustBadges() {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceEvenly
    ) {
        TrustBadge(
            icon = Icons.Default.Lock,
            title = "256-bit SSL",
            subtitle = "Encrypted"
        )
        TrustBadge(
            icon = Icons.Default.VerifiedUser,
            title = "OAuth 2.0",
            subtitle = "Secure Auth"
        )
        TrustBadge(
            icon = Icons.Default.Shield,
            title = "SEBI",
            subtitle = "Compliant"
        )
    }
}

@Composable
private fun TrustBadge(
    icon: ImageVector,
    title: String,
    subtitle: String
) {
    Column(
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Box(
            modifier = Modifier
                .size(48.dp)
                .clip(CircleShape)
                .background(Color.White.copy(alpha = 0.15f)),
            contentAlignment = Alignment.Center
        ) {
            Icon(
                imageVector = icon,
                contentDescription = null,
                tint = Color.White.copy(alpha = 0.9f),
                modifier = Modifier.size(24.dp)
            )
        }
        Spacer(modifier = Modifier.height(8.dp))
        Text(
            text = title,
            style = MaterialTheme.typography.labelMedium,
            fontWeight = FontWeight.SemiBold,
            color = Color.White
        )
        Text(
            text = subtitle,
            style = MaterialTheme.typography.labelSmall,
            color = Color.White.copy(alpha = 0.6f)
        )
    }
}
