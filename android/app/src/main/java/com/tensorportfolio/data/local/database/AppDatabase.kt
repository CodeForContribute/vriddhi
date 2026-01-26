package com.tensorportfolio.data.local.database

import android.content.Context
import androidx.room.Database
import androidx.room.Room
import androidx.room.RoomDatabase
import androidx.room.TypeConverter
import androidx.room.TypeConverters
import com.tensorportfolio.data.local.database.dao.*
import com.tensorportfolio.data.local.database.entities.*
import java.math.BigDecimal
import java.time.Instant
import java.time.LocalDate
import java.time.LocalDateTime
import java.time.ZoneOffset

@Database(
    entities = [
        CachedPortfolio::class,
        CachedHolding::class,
        CachedTaxLot::class,
        CachedPrice::class,
        CachedMarketRegime::class,
        CachedBroker::class,
        PendingSync::class,
        CachedNotification::class
    ],
    version = 1,
    exportSchema = true
)
@TypeConverters(Converters::class)
abstract class AppDatabase : RoomDatabase() {

    abstract fun portfolioDao(): PortfolioDao
    abstract fun holdingDao(): HoldingDao
    abstract fun taxLotDao(): TaxLotDao
    abstract fun notificationDao(): NotificationDao
    abstract fun marketDataDao(): MarketDataDao
    abstract fun brokerDao(): BrokerDao
    abstract fun syncDao(): SyncDao
    abstract fun priceDao(): PriceDao

    companion object {
        private const val DATABASE_NAME = "tensor_portfolio_db"

        @Volatile
        private var INSTANCE: AppDatabase? = null

        fun getInstance(context: Context): AppDatabase {
            return INSTANCE ?: synchronized(this) {
                INSTANCE ?: buildDatabase(context).also { INSTANCE = it }
            }
        }

        private fun buildDatabase(context: Context): AppDatabase {
            return Room.databaseBuilder(
                context.applicationContext,
                AppDatabase::class.java,
                DATABASE_NAME
            )
                .fallbackToDestructiveMigration()
                .build()
        }
    }
}

class Converters {
    // BigDecimal converters
    @TypeConverter
    fun fromBigDecimal(value: BigDecimal?): String? = value?.toString()

    @TypeConverter
    fun toBigDecimal(value: String?): BigDecimal? = value?.let { BigDecimal(it) }

    // Instant converters
    @TypeConverter
    fun fromInstant(value: Instant?): Long? = value?.toEpochMilli()

    @TypeConverter
    fun toInstant(value: Long?): Instant? = value?.let { Instant.ofEpochMilli(it) }

    // LocalDateTime converters
    @TypeConverter
    fun fromLocalDateTime(value: LocalDateTime?): Long? =
        value?.toInstant(ZoneOffset.UTC)?.toEpochMilli()

    @TypeConverter
    fun toLocalDateTime(value: Long?): LocalDateTime? =
        value?.let { LocalDateTime.ofInstant(Instant.ofEpochMilli(it), ZoneOffset.UTC) }

    // LocalDate converters
    @TypeConverter
    fun fromLocalDate(value: LocalDate?): Long? =
        value?.atStartOfDay()?.toInstant(ZoneOffset.UTC)?.toEpochMilli()

    @TypeConverter
    fun toLocalDate(value: Long?): LocalDate? =
        value?.let {
            Instant.ofEpochMilli(it).atZone(ZoneOffset.UTC).toLocalDate()
        }

    // Map<String, BigDecimal> converters for market regime probabilities
    @TypeConverter
    fun fromBigDecimalMap(value: Map<String, BigDecimal>?): String? {
        return value?.entries?.joinToString(";") { "${it.key}=${it.value}" }
    }

    @TypeConverter
    fun toBigDecimalMap(value: String?): Map<String, BigDecimal>? {
        if (value.isNullOrEmpty()) return emptyMap()
        return value.split(";")
            .filter { it.contains("=") }
            .associate {
                val (key, v) = it.split("=", limit = 2)
                key to BigDecimal(v)
            }
    }
}
