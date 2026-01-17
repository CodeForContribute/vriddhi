package com.tensorportfolio.presentation.screens.auth

import androidx.compose.animation.*
import androidx.compose.animation.core.*
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.ArrowForward
import androidx.compose.material.icons.automirrored.filled.ShowChart
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.blur
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.scale
import androidx.compose.ui.focus.FocusDirection
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.tensorportfolio.presentation.components.common.GlassmorphismCard
import com.tensorportfolio.presentation.components.common.GradientButton
import com.tensorportfolio.presentation.components.common.HorizontalDivider
import com.tensorportfolio.presentation.components.common.PremiumTextField
import com.tensorportfolio.presentation.theme.TensorGradients
import com.tensorportfolio.presentation.viewmodels.auth.AuthViewModel
import org.koin.androidx.compose.koinViewModel

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun RegisterScreen(
    onRegisterSuccess: () -> Unit,
    onNavigateToLogin: () -> Unit,
    viewModel: AuthViewModel = koinViewModel()
) {
    val uiState by viewModel.uiState.collectAsState()
    val focusManager = LocalFocusManager.current

    val fullName by viewModel.registerFullName.collectAsState()
    val email by viewModel.registerEmail.collectAsState()
    val phone by viewModel.registerPhone.collectAsState()
    val password by viewModel.registerPassword.collectAsState()
    val confirmPassword by viewModel.registerConfirmPassword.collectAsState()

    var currentStep by remember { mutableIntStateOf(0) }
    var passwordVisible by remember { mutableStateOf(false) }
    var confirmPasswordVisible by remember { mutableStateOf(false) }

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

    LaunchedEffect(uiState.isAuthenticated) {
        if (uiState.isAuthenticated) {
            onRegisterSuccess()
        }
    }

    val steps = listOf(
        StepInfo("Personal", Icons.Default.Person),
        StepInfo("Security", Icons.Default.Lock),
        StepInfo("Verify", Icons.Default.CheckCircle)
    )

    Box(
        modifier = Modifier
            .fillMaxSize()
            .background(
                brush = Brush.linearGradient(
                    colors = listOf(
                        Color(0xFF1E40AF),
                        Color(0xFF7C3AED),
                        Color(0xFF2563EB)
                    ),
                    start = Offset(gradientOffset, 0f),
                    end = Offset(1500f - gradientOffset, 2000f)
                )
            )
    ) {
        // Background decorations
        RegisterBackgroundDecor(gradientOffset)

        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(24.dp),
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Spacer(modifier = Modifier.height(24.dp))

            // Back button and title
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically
            ) {
                IconButton(
                    onClick = {
                        if (currentStep > 0) currentStep-- else onNavigateToLogin()
                    }
                ) {
                    Icon(
                        imageVector = Icons.AutoMirrored.Filled.ArrowBack,
                        contentDescription = "Back",
                        tint = Color.White
                    )
                }
                Spacer(modifier = Modifier.weight(1f))
                TextButton(onClick = onNavigateToLogin) {
                    Text(
                        text = "Sign In",
                        color = Color.White,
                        fontWeight = FontWeight.SemiBold
                    )
                }
            }

            Spacer(modifier = Modifier.height(16.dp))

            // Logo and title
            Icon(
                imageVector = Icons.AutoMirrored.Filled.ShowChart,
                contentDescription = null,
                modifier = Modifier.size(56.dp),
                tint = Color.White
            )

            Spacer(modifier = Modifier.height(8.dp))

            Text(
                text = "Create Account",
                style = MaterialTheme.typography.headlineMedium,
                fontWeight = FontWeight.Bold,
                color = Color.White
            )

            Text(
                text = "Join thousands of smart investors",
                style = MaterialTheme.typography.bodyMedium,
                color = Color.White.copy(alpha = 0.8f)
            )

            Spacer(modifier = Modifier.height(32.dp))

            // Step Progress Indicator
            StepProgressIndicator(
                steps = steps,
                currentStep = currentStep
            )

            Spacer(modifier = Modifier.height(28.dp))

            // Form Card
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
                        targetState = currentStep,
                        transitionSpec = {
                            if (targetState > initialState) {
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
                            0 -> PersonalInfoStep(
                                fullName = fullName,
                                onFullNameChange = { viewModel.registerFullName.value = it },
                                email = email,
                                onEmailChange = { viewModel.registerEmail.value = it },
                                phone = phone,
                                onPhoneChange = { viewModel.registerPhone.value = it },
                                focusManager = focusManager
                            )
                            1 -> SecurityStep(
                                password = password,
                                onPasswordChange = { viewModel.registerPassword.value = it },
                                confirmPassword = confirmPassword,
                                onConfirmPasswordChange = { viewModel.registerConfirmPassword.value = it },
                                passwordVisible = passwordVisible,
                                onPasswordVisibleChange = { passwordVisible = it },
                                confirmPasswordVisible = confirmPasswordVisible,
                                onConfirmPasswordVisibleChange = { confirmPasswordVisible = it },
                                focusManager = focusManager
                            )
                            2 -> VerifyStep(
                                fullName = fullName,
                                email = email,
                                phone = phone
                            )
                        }
                    }

                    Spacer(modifier = Modifier.height(24.dp))

                    // Error Message
                    AnimatedVisibility(
                        visible = uiState.errorMessage != null,
                        enter = fadeIn() + expandVertically(),
                        exit = fadeOut() + shrinkVertically()
                    ) {
                        uiState.errorMessage?.let { error ->
                            Surface(
                                modifier = Modifier.fillMaxWidth(),
                                shape = RoundedCornerShape(12.dp),
                                color = Color(0xFFEF4444).copy(alpha = 0.2f)
                            ) {
                                Row(
                                    modifier = Modifier.padding(12.dp),
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    Icon(
                                        imageVector = Icons.Default.Error,
                                        contentDescription = null,
                                        tint = Color(0xFFFCA5A5),
                                        modifier = Modifier.size(20.dp)
                                    )
                                    Spacer(modifier = Modifier.width(8.dp))
                                    Text(
                                        text = error,
                                        style = MaterialTheme.typography.bodySmall,
                                        color = Color.White
                                    )
                                }
                            }
                            Spacer(modifier = Modifier.height(16.dp))
                        }
                    }

                    // Navigation Buttons
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(12.dp)
                    ) {
                        if (currentStep > 0) {
                            OutlinedButton(
                                onClick = { currentStep-- },
                                modifier = Modifier
                                    .weight(1f)
                                    .height(52.dp),
                                shape = RoundedCornerShape(14.dp),
                                colors = ButtonDefaults.outlinedButtonColors(
                                    contentColor = Color.White
                                ),
                                border = androidx.compose.foundation.BorderStroke(
                                    1.5.dp,
                                    Color.White.copy(alpha = 0.5f)
                                )
                            ) {
                                Icon(
                                    imageVector = Icons.AutoMirrored.Filled.ArrowBack,
                                    contentDescription = null,
                                    modifier = Modifier.size(18.dp)
                                )
                                Spacer(modifier = Modifier.width(8.dp))
                                Text("Back")
                            }
                        }

                        GradientButton(
                            text = if (currentStep == 2) "Create Account" else "Continue",
                            onClick = {
                                if (currentStep < 2) {
                                    currentStep++
                                } else {
                                    viewModel.register()
                                }
                            },
                            modifier = Modifier
                                .weight(if (currentStep > 0) 1.5f else 1f)
                                .height(52.dp),
                            enabled = when (currentStep) {
                                0 -> fullName.isNotBlank() && email.isNotBlank()
                                1 -> password.isNotBlank() && confirmPassword.isNotBlank() && password == confirmPassword
                                else -> true
                            } && !uiState.isLoading,
                            loading = uiState.isLoading && currentStep == 2,
                            gradientColors = listOf(Color.White, Color.White.copy(alpha = 0.9f)),
                            icon = if (currentStep < 2) Icons.AutoMirrored.Filled.ArrowForward else null
                        )
                    }
                }
            }

            Spacer(modifier = Modifier.height(24.dp))

            // Login link
            Row(
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = "Already have an account?",
                    style = MaterialTheme.typography.bodyMedium,
                    color = Color.White.copy(alpha = 0.8f)
                )
                TextButton(onClick = onNavigateToLogin) {
                    Text(
                        text = "Sign In",
                        style = MaterialTheme.typography.bodyMedium,
                        fontWeight = FontWeight.Bold,
                        color = Color.White
                    )
                }
            }

            Spacer(modifier = Modifier.height(16.dp))

            // Terms
            Text(
                text = "By creating an account, you agree to our Terms of Service and Privacy Policy",
                style = MaterialTheme.typography.bodySmall,
                color = Color.White.copy(alpha = 0.6f),
                textAlign = TextAlign.Center
            )

            Spacer(modifier = Modifier.height(24.dp))
        }
    }
}

@Composable
private fun RegisterBackgroundDecor(gradientOffset: Float) {
    Box(modifier = Modifier.fillMaxSize()) {
        Box(
            modifier = Modifier
                .size(280.dp)
                .offset(x = (-80).dp + (gradientOffset / 25).dp, y = 150.dp)
                .blur(70.dp)
                .background(Color(0xFF0EA5E9).copy(alpha = 0.3f), CircleShape)
        )
        Box(
            modifier = Modifier
                .size(200.dp)
                .offset(x = 220.dp - (gradientOffset / 30).dp, y = 400.dp)
                .blur(60.dp)
                .background(Color(0xFF7C3AED).copy(alpha = 0.35f), CircleShape)
        )
    }
}

data class StepInfo(val title: String, val icon: ImageVector)

@Composable
private fun StepProgressIndicator(
    steps: List<StepInfo>,
    currentStep: Int
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceEvenly,
        verticalAlignment = Alignment.CenterVertically
    ) {
        steps.forEachIndexed { index, step ->
            val isActive = index <= currentStep
            val isCompleted = index < currentStep

            val scale by animateFloatAsState(
                targetValue = if (index == currentStep) 1.1f else 1f,
                animationSpec = spring(dampingRatio = Spring.DampingRatioMediumBouncy),
                label = "scale"
            )

            Column(
                horizontalAlignment = Alignment.CenterHorizontally,
                modifier = Modifier.weight(1f)
            ) {
                Box(
                    modifier = Modifier
                        .scale(scale)
                        .size(48.dp)
                        .clip(CircleShape)
                        .background(
                            if (isActive) Color.White.copy(alpha = 0.25f)
                            else Color.White.copy(alpha = 0.1f)
                        )
                        .border(
                            width = if (isActive) 2.dp else 1.dp,
                            color = if (isActive) Color.White else Color.White.copy(alpha = 0.3f),
                            shape = CircleShape
                        ),
                    contentAlignment = Alignment.Center
                ) {
                    if (isCompleted) {
                        Icon(
                            imageVector = Icons.Default.Check,
                            contentDescription = null,
                            tint = Color.White,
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
                    color = if (isActive) Color.White else Color.White.copy(alpha = 0.6f)
                )
            }

            if (index < steps.size - 1) {
                val lineProgress by animateFloatAsState(
                    targetValue = if (index < currentStep) 1f else 0f,
                    animationSpec = tween(300),
                    label = "lineProgress"
                )

                Box(
                    modifier = Modifier
                        .weight(0.5f)
                        .height(2.dp)
                        .padding(horizontal = 8.dp)
                        .background(Color.White.copy(alpha = 0.2f), RoundedCornerShape(1.dp))
                ) {
                    Box(
                        modifier = Modifier
                            .fillMaxHeight()
                            .fillMaxWidth(lineProgress)
                            .background(Color.White, RoundedCornerShape(1.dp))
                    )
                }
            }
        }
    }
}

@Composable
private fun PersonalInfoStep(
    fullName: String,
    onFullNameChange: (String) -> Unit,
    email: String,
    onEmailChange: (String) -> Unit,
    phone: String,
    onPhoneChange: (String) -> Unit,
    focusManager: androidx.compose.ui.focus.FocusManager
) {
    Column {
        Text(
            text = "Personal Information",
            style = MaterialTheme.typography.titleLarge,
            fontWeight = FontWeight.Bold,
            color = Color.White
        )
        Text(
            text = "Tell us a bit about yourself",
            style = MaterialTheme.typography.bodyMedium,
            color = Color.White.copy(alpha = 0.7f)
        )

        Spacer(modifier = Modifier.height(24.dp))

        PremiumTextField(
            value = fullName,
            onValueChange = onFullNameChange,
            label = "Full Name",
            placeholder = "Enter your full name",
            leadingIcon = Icons.Default.Person,
            backgroundColor = Color.White.copy(alpha = 0.12f),
            focusedBorderColor = Color.White.copy(alpha = 0.5f),
            unfocusedBorderColor = Color.White.copy(alpha = 0.2f),
            keyboardOptions = KeyboardOptions(
                keyboardType = KeyboardType.Text,
                imeAction = ImeAction.Next
            ),
            keyboardActions = KeyboardActions(
                onNext = { focusManager.moveFocus(FocusDirection.Down) }
            )
        )

        Spacer(modifier = Modifier.height(16.dp))

        PremiumTextField(
            value = email,
            onValueChange = onEmailChange,
            label = "Email Address",
            placeholder = "you@example.com",
            leadingIcon = Icons.Default.Email,
            backgroundColor = Color.White.copy(alpha = 0.12f),
            focusedBorderColor = Color.White.copy(alpha = 0.5f),
            unfocusedBorderColor = Color.White.copy(alpha = 0.2f),
            keyboardOptions = KeyboardOptions(
                keyboardType = KeyboardType.Email,
                imeAction = ImeAction.Next
            ),
            keyboardActions = KeyboardActions(
                onNext = { focusManager.moveFocus(FocusDirection.Down) }
            )
        )

        Spacer(modifier = Modifier.height(16.dp))

        PremiumTextField(
            value = phone,
            onValueChange = onPhoneChange,
            label = "Phone Number (Optional)",
            placeholder = "+91 XXXXX XXXXX",
            leadingIcon = Icons.Default.Phone,
            backgroundColor = Color.White.copy(alpha = 0.12f),
            focusedBorderColor = Color.White.copy(alpha = 0.5f),
            unfocusedBorderColor = Color.White.copy(alpha = 0.2f),
            keyboardOptions = KeyboardOptions(
                keyboardType = KeyboardType.Phone,
                imeAction = ImeAction.Done
            ),
            keyboardActions = KeyboardActions(
                onDone = { focusManager.clearFocus() }
            )
        )
    }
}

@Composable
private fun SecurityStep(
    password: String,
    onPasswordChange: (String) -> Unit,
    confirmPassword: String,
    onConfirmPasswordChange: (String) -> Unit,
    passwordVisible: Boolean,
    onPasswordVisibleChange: (Boolean) -> Unit,
    confirmPasswordVisible: Boolean,
    onConfirmPasswordVisibleChange: (Boolean) -> Unit,
    focusManager: androidx.compose.ui.focus.FocusManager
) {
    Column {
        Text(
            text = "Create Password",
            style = MaterialTheme.typography.titleLarge,
            fontWeight = FontWeight.Bold,
            color = Color.White
        )
        Text(
            text = "Secure your account with a strong password",
            style = MaterialTheme.typography.bodyMedium,
            color = Color.White.copy(alpha = 0.7f)
        )

        Spacer(modifier = Modifier.height(24.dp))

        PremiumTextField(
            value = password,
            onValueChange = onPasswordChange,
            label = "Password",
            placeholder = "Create a strong password",
            leadingIcon = Icons.Default.Lock,
            backgroundColor = Color.White.copy(alpha = 0.12f),
            focusedBorderColor = Color.White.copy(alpha = 0.5f),
            unfocusedBorderColor = Color.White.copy(alpha = 0.2f),
            visualTransformation = if (passwordVisible) VisualTransformation.None
                                  else PasswordVisualTransformation(),
            trailingIcon = {
                IconButton(onClick = { onPasswordVisibleChange(!passwordVisible) }) {
                    Icon(
                        imageVector = if (passwordVisible) Icons.Default.VisibilityOff
                                     else Icons.Default.Visibility,
                        contentDescription = null,
                        tint = Color.White.copy(alpha = 0.7f),
                        modifier = Modifier.size(20.dp)
                    )
                }
            },
            keyboardOptions = KeyboardOptions(
                keyboardType = KeyboardType.Password,
                imeAction = ImeAction.Next
            ),
            keyboardActions = KeyboardActions(
                onNext = { focusManager.moveFocus(FocusDirection.Down) }
            )
        )

        Spacer(modifier = Modifier.height(12.dp))

        // Password Strength Meter
        PasswordStrengthMeter(password = password)

        Spacer(modifier = Modifier.height(16.dp))

        // Password Requirements
        PasswordRequirementsCard(password = password)

        Spacer(modifier = Modifier.height(16.dp))

        PremiumTextField(
            value = confirmPassword,
            onValueChange = onConfirmPasswordChange,
            label = "Confirm Password",
            placeholder = "Re-enter your password",
            leadingIcon = Icons.Default.Lock,
            isError = confirmPassword.isNotEmpty() && password != confirmPassword,
            errorMessage = if (confirmPassword.isNotEmpty() && password != confirmPassword)
                          "Passwords don't match" else null,
            backgroundColor = Color.White.copy(alpha = 0.12f),
            focusedBorderColor = Color.White.copy(alpha = 0.5f),
            unfocusedBorderColor = Color.White.copy(alpha = 0.2f),
            visualTransformation = if (confirmPasswordVisible) VisualTransformation.None
                                  else PasswordVisualTransformation(),
            trailingIcon = {
                IconButton(onClick = { onConfirmPasswordVisibleChange(!confirmPasswordVisible) }) {
                    Icon(
                        imageVector = if (confirmPasswordVisible) Icons.Default.VisibilityOff
                                     else Icons.Default.Visibility,
                        contentDescription = null,
                        tint = Color.White.copy(alpha = 0.7f),
                        modifier = Modifier.size(20.dp)
                    )
                }
            },
            keyboardOptions = KeyboardOptions(
                keyboardType = KeyboardType.Password,
                imeAction = ImeAction.Done
            ),
            keyboardActions = KeyboardActions(
                onDone = { focusManager.clearFocus() }
            )
        )
    }
}

@Composable
private fun PasswordStrengthMeter(password: String) {
    val strength = calculatePasswordStrength(password)
    val (strengthText, strengthColor) = when {
        strength >= 4 -> "Strong" to Color(0xFF22C55E)
        strength >= 3 -> "Good" to Color(0xFF84CC16)
        strength >= 2 -> "Fair" to Color(0xFFF59E0B)
        strength >= 1 -> "Weak" to Color(0xFFF97316)
        else -> "Too Weak" to Color(0xFFEF4444)
    }

    val animatedProgress by animateFloatAsState(
        targetValue = strength / 4f,
        animationSpec = spring(stiffness = Spring.StiffnessMedium),
        label = "strengthProgress"
    )

    Column {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(
                text = "Password Strength",
                style = MaterialTheme.typography.labelMedium,
                color = Color.White.copy(alpha = 0.7f)
            )
            Text(
                text = if (password.isNotEmpty()) strengthText else "",
                style = MaterialTheme.typography.labelMedium,
                fontWeight = FontWeight.SemiBold,
                color = strengthColor
            )
        }

        Spacer(modifier = Modifier.height(8.dp))

        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(4.dp)
        ) {
            repeat(4) { index ->
                val segmentProgress = (animatedProgress * 4 - index).coerceIn(0f, 1f)
                val segmentColor = when {
                    segmentProgress > 0 -> strengthColor
                    else -> Color.White.copy(alpha = 0.2f)
                }

                Box(
                    modifier = Modifier
                        .weight(1f)
                        .height(4.dp)
                        .clip(RoundedCornerShape(2.dp))
                        .background(Color.White.copy(alpha = 0.15f))
                ) {
                    Box(
                        modifier = Modifier
                            .fillMaxHeight()
                            .fillMaxWidth(segmentProgress)
                            .background(segmentColor, RoundedCornerShape(2.dp))
                    )
                }
            }
        }
    }
}

@Composable
private fun PasswordRequirementsCard(password: String) {
    Surface(
        shape = RoundedCornerShape(16.dp),
        color = Color.White.copy(alpha = 0.1f)
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            AnimatedPasswordRequirement("At least 8 characters", password.length >= 8)
            AnimatedPasswordRequirement("Uppercase letter", password.any { it.isUpperCase() })
            AnimatedPasswordRequirement("Lowercase letter", password.any { it.isLowerCase() })
            AnimatedPasswordRequirement("Number", password.any { it.isDigit() })
            AnimatedPasswordRequirement("Special character", password.any { !it.isLetterOrDigit() })
        }
    }
}

@Composable
private fun AnimatedPasswordRequirement(text: String, met: Boolean) {
    val scale by animateFloatAsState(
        targetValue = if (met) 1f else 0.95f,
        animationSpec = spring(dampingRatio = Spring.DampingRatioMediumBouncy),
        label = "scale"
    )

    val iconColor by animateColorAsState(
        targetValue = if (met) Color(0xFF22C55E) else Color.White.copy(alpha = 0.4f),
        label = "iconColor"
    )

    Row(
        modifier = Modifier.scale(scale),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(10.dp)
    ) {
        Icon(
            imageVector = if (met) Icons.Default.CheckCircle else Icons.Default.RadioButtonUnchecked,
            contentDescription = null,
            modifier = Modifier.size(18.dp),
            tint = iconColor
        )
        Text(
            text = text,
            style = MaterialTheme.typography.bodySmall,
            color = if (met) Color.White else Color.White.copy(alpha = 0.6f)
        )
    }
}

@Composable
private fun VerifyStep(
    fullName: String,
    email: String,
    phone: String
) {
    Column {
        Text(
            text = "Review & Confirm",
            style = MaterialTheme.typography.titleLarge,
            fontWeight = FontWeight.Bold,
            color = Color.White
        )
        Text(
            text = "Please verify your information",
            style = MaterialTheme.typography.bodyMedium,
            color = Color.White.copy(alpha = 0.7f)
        )

        Spacer(modifier = Modifier.height(24.dp))

        Surface(
            shape = RoundedCornerShape(16.dp),
            color = Color.White.copy(alpha = 0.1f)
        ) {
            Column(
                modifier = Modifier.padding(20.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp)
            ) {
                VerifyInfoRow(
                    icon = Icons.Default.Person,
                    label = "Full Name",
                    value = fullName
                )
                HorizontalDivider(color = Color.White.copy(alpha = 0.1f))
                VerifyInfoRow(
                    icon = Icons.Default.Email,
                    label = "Email",
                    value = email
                )
                if (phone.isNotBlank()) {
                    HorizontalDivider(color = Color.White.copy(alpha = 0.1f))
                    VerifyInfoRow(
                        icon = Icons.Default.Phone,
                        label = "Phone",
                        value = phone
                    )
                }
            }
        }

        Spacer(modifier = Modifier.height(20.dp))

        // Trust badges
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceEvenly
        ) {
            TrustBadge(icon = Icons.Default.Lock, text = "256-bit SSL")
            TrustBadge(icon = Icons.Default.Shield, text = "Secure")
            TrustBadge(icon = Icons.Default.VerifiedUser, text = "OAuth 2.0")
        }
    }
}

@Composable
private fun VerifyInfoRow(
    icon: ImageVector,
    label: String,
    value: String
) {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(12.dp)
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
                tint = Color.White.copy(alpha = 0.8f),
                modifier = Modifier.size(20.dp)
            )
        }
        Column {
            Text(
                text = label,
                style = MaterialTheme.typography.labelMedium,
                color = Color.White.copy(alpha = 0.6f)
            )
            Text(
                text = value,
                style = MaterialTheme.typography.bodyLarge,
                fontWeight = FontWeight.Medium,
                color = Color.White
            )
        }
    }
}

@Composable
private fun TrustBadge(icon: ImageVector, text: String) {
    Column(
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Icon(
            imageVector = icon,
            contentDescription = null,
            tint = Color.White.copy(alpha = 0.7f),
            modifier = Modifier.size(24.dp)
        )
        Spacer(modifier = Modifier.height(4.dp))
        Text(
            text = text,
            style = MaterialTheme.typography.labelSmall,
            color = Color.White.copy(alpha = 0.6f)
        )
    }
}

private fun calculatePasswordStrength(password: String): Int {
    var strength = 0
    if (password.length >= 8) strength++
    if (password.any { it.isUpperCase() } && password.any { it.isLowerCase() }) strength++
    if (password.any { it.isDigit() }) strength++
    if (password.any { !it.isLetterOrDigit() }) strength++
    return strength
}
