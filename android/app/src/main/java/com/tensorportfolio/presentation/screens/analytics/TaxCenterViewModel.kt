package com.tensorportfolio.presentation.screens.analytics

import android.content.SharedPreferences
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.tensorportfolio.core.utils.Constants
import com.tensorportfolio.data.network.ApiService
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.math.BigDecimal
import java.time.LocalDate

data class TaxSummary(
    val stcgAmount: BigDecimal,
    val stcgTax: BigDecimal,
    val ltcgAmount: BigDecimal,
    val ltcgTax: BigDecimal,
    val ltcgExemptionUsed: BigDecimal
)

data class TaxHarvestOpportunity(
    val symbol: String,
    val unrealizedLoss: BigDecimal,
    val potentialSavings: BigDecimal,
    val isLongTerm: Boolean,
    val holdingId: String
)

data class RealizedGain(
    val symbol: String,
    val saleDate: LocalDate,
    val gainAmount: BigDecimal,
    val isLongTerm: Boolean
)

data class TaxDeadline(
    val title: String,
    val description: String,
    val date: LocalDate
)

data class TaxCenterUiState(
    val isLoading: Boolean = false,
    val selectedFiscalYear: String = "FY 2024-25",
    val availableFiscalYears: List<String> = listOf("FY 2024-25", "FY 2023-24", "FY 2022-23"),
    val taxSummary: TaxSummary? = null,
    val harvestOpportunities: List<TaxHarvestOpportunity> = emptyList(),
    val realizedGains: List<RealizedGain> = emptyList(),
    val unrealizedGainsByType: Map<String, BigDecimal> = emptyMap(),
    val taxDeadlines: List<TaxDeadline> = emptyList(),
    val errorMessage: String? = null
)

class TaxCenterViewModel(
    private val apiService: ApiService,
    private val sharedPreferences: SharedPreferences
) : ViewModel() {

    private val _uiState = MutableStateFlow(TaxCenterUiState())
    val uiState: StateFlow<TaxCenterUiState> = _uiState.asStateFlow()

    fun loadTaxData() {
        val portfolioId = sharedPreferences.getString(Constants.SharedPrefs.ACTIVE_PORTFOLIO_ID, null)
            ?: return

        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true) }

            // Load data in parallel
            val summaryDeferred = async { loadTaxSummary(portfolioId) }
            val harvestDeferred = async { loadHarvestOpportunities(portfolioId) }
            val realizedDeferred = async { loadRealizedGains(portfolioId) }
            val unrealizedDeferred = async { loadUnrealizedGains(portfolioId) }

            summaryDeferred.await()
            harvestDeferred.await()
            realizedDeferred.await()
            unrealizedDeferred.await()

            // Load static tax calendar
            loadTaxCalendar()

            _uiState.update { it.copy(isLoading = false) }
        }
    }

    fun selectFiscalYear(year: String) {
        _uiState.update { it.copy(selectedFiscalYear = year) }
        loadTaxData()
    }

    private suspend fun loadTaxSummary(portfolioId: String) {
        try {
            val response = apiService.getTaxSummary(portfolioId)
            if (response.isSuccessful) {
                response.body()?.let { data ->
                    val summary = TaxSummary(
                        stcgAmount = data.stcgAmount,
                        stcgTax = data.stcgTax,
                        ltcgAmount = data.ltcgAmount,
                        ltcgTax = data.ltcgTax,
                        ltcgExemptionUsed = data.ltcgExemptionUsed
                    )
                    _uiState.update { it.copy(taxSummary = summary) }
                }
            }
        } catch (e: Exception) {
            // Generate sample data on error
            val sampleSummary = TaxSummary(
                stcgAmount = BigDecimal("45000"),
                stcgTax = BigDecimal("6750"),
                ltcgAmount = BigDecimal("180000"),
                ltcgTax = BigDecimal("8000"),
                ltcgExemptionUsed = BigDecimal("100000")
            )
            _uiState.update { it.copy(taxSummary = sampleSummary) }
        }
    }

    private suspend fun loadHarvestOpportunities(portfolioId: String) {
        try {
            val response = apiService.getHarvestOpportunities(portfolioId)
            if (response.isSuccessful) {
                response.body()?.let { data ->
                    val opportunities = data.map { opp: com.tensorportfolio.data.network.HarvestOpportunity ->
                        TaxHarvestOpportunity(
                            symbol = opp.symbol,
                            unrealizedLoss = opp.unrealizedLoss,
                            potentialSavings = opp.taxSavings,
                            isLongTerm = (opp.daysUntilWashSaleClear ?: 0) > 365,
                            holdingId = opp.symbol  // Use symbol as ID
                        )
                    }
                    _uiState.update { it.copy(harvestOpportunities = opportunities) }
                }
            }
        } catch (e: Exception) {
            // Generate sample data on error
            val sampleOpportunities = listOf(
                TaxHarvestOpportunity(
                    symbol = "PAYTM",
                    unrealizedLoss = BigDecimal("-45000"),
                    potentialSavings = BigDecimal("6750"),
                    isLongTerm = false,
                    holdingId = "1"
                ),
                TaxHarvestOpportunity(
                    symbol = "ZOMATO",
                    unrealizedLoss = BigDecimal("-28000"),
                    potentialSavings = BigDecimal("2800"),
                    isLongTerm = true,
                    holdingId = "2"
                )
            )
            _uiState.update { it.copy(harvestOpportunities = sampleOpportunities) }
        }
    }

    private suspend fun loadRealizedGains(portfolioId: String) {
        try {
            val response = apiService.getRealizedGains(portfolioId)
            if (response.isSuccessful) {
                response.body()?.let { data ->
                    val gains = data.gains.map { gain ->
                        RealizedGain(
                            symbol = gain.symbol,
                            saleDate = LocalDate.parse(gain.saleDate),
                            gainAmount = gain.gainAmount,
                            isLongTerm = gain.isLongTerm
                        )
                    }
                    _uiState.update { it.copy(realizedGains = gains) }
                }
            }
        } catch (e: Exception) {
            // Generate sample data on error
            val sampleGains = listOf(
                RealizedGain(
                    symbol = "RELIANCE",
                    saleDate = LocalDate.of(2024, 9, 15),
                    gainAmount = BigDecimal("35000"),
                    isLongTerm = true
                ),
                RealizedGain(
                    symbol = "TCS",
                    saleDate = LocalDate.of(2024, 10, 20),
                    gainAmount = BigDecimal("18500"),
                    isLongTerm = true
                ),
                RealizedGain(
                    symbol = "INFY",
                    saleDate = LocalDate.of(2024, 11, 5),
                    gainAmount = BigDecimal("-8200"),
                    isLongTerm = false
                )
            )
            _uiState.update { it.copy(realizedGains = sampleGains) }
        }
    }

    private suspend fun loadUnrealizedGains(portfolioId: String) {
        try {
            val response = apiService.getUnrealizedGains(portfolioId)
            if (response.isSuccessful) {
                response.body()?.let { data ->
                    _uiState.update {
                        it.copy(
                            unrealizedGainsByType = mapOf(
                                "stcg" to data.stcgUnrealized,
                                "ltcg" to data.ltcgUnrealized
                            )
                        )
                    }
                }
            }
        } catch (e: Exception) {
            // Generate sample data on error
            _uiState.update {
                it.copy(
                    unrealizedGainsByType = mapOf(
                        "stcg" to BigDecimal("125000"),
                        "ltcg" to BigDecimal("485000")
                    )
                )
            }
        }
    }

    private fun loadTaxCalendar() {
        val currentYear = LocalDate.now().year
        val fyEndYear = if (LocalDate.now().monthValue >= 4) currentYear + 1 else currentYear

        val deadlines = listOf(
            TaxDeadline(
                title = "Advance Tax Q1",
                description = "First installment (15% of tax liability)",
                date = LocalDate.of(fyEndYear - 1, 6, 15)
            ),
            TaxDeadline(
                title = "Advance Tax Q2",
                description = "Second installment (45% cumulative)",
                date = LocalDate.of(fyEndYear - 1, 9, 15)
            ),
            TaxDeadline(
                title = "Advance Tax Q3",
                description = "Third installment (75% cumulative)",
                date = LocalDate.of(fyEndYear - 1, 12, 15)
            ),
            TaxDeadline(
                title = "Advance Tax Q4",
                description = "Final installment (100%)",
                date = LocalDate.of(fyEndYear, 3, 15)
            ),
            TaxDeadline(
                title = "ITR Filing (No Audit)",
                description = "Income Tax Return due date",
                date = LocalDate.of(fyEndYear, 7, 31)
            ),
            TaxDeadline(
                title = "ITR Filing (Audit)",
                description = "For cases requiring audit",
                date = LocalDate.of(fyEndYear, 10, 31)
            ),
            TaxDeadline(
                title = "Belated ITR",
                description = "Last date for belated return",
                date = LocalDate.of(fyEndYear, 12, 31)
            )
        )

        _uiState.update { it.copy(taxDeadlines = deadlines) }
    }
}

// API Response Types
data class TaxSummaryResponse(
    val portfolioId: String,
    val stcgAmount: BigDecimal,
    val stcgTax: BigDecimal,
    val ltcgAmount: BigDecimal,
    val ltcgTax: BigDecimal,
    val ltcgExemptionUsed: BigDecimal
)

data class HarvestOpportunitiesResponse(
    val opportunities: List<HarvestOpportunityResponse>
)

data class HarvestOpportunityResponse(
    val symbol: String,
    val unrealizedLoss: BigDecimal,
    val potentialSavings: BigDecimal,
    val isLongTerm: Boolean,
    val holdingId: String
)

data class RealizedGainsResponse(
    val gains: List<RealizedGainResponse>
)

data class RealizedGainResponse(
    val symbol: String,
    val saleDate: String,
    val gainAmount: BigDecimal,
    val isLongTerm: Boolean
)

data class UnrealizedGainsResponse(
    val stcgUnrealized: BigDecimal,
    val ltcgUnrealized: BigDecimal
)
