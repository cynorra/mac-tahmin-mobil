package com.matchpick.app.data.repository

import kotlin.coroutines.resume
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withTimeoutOrNull
import android.content.Context
import com.android.installreferrer.api.InstallReferrerClient
import com.android.installreferrer.api.InstallReferrerStateListener
import com.google.firebase.auth.FirebaseAuth
import com.google.firebase.auth.FirebaseUser
import com.google.firebase.firestore.FieldValue
import com.google.firebase.firestore.FirebaseFirestore
import com.google.firebase.firestore.SetOptions
import kotlinx.coroutines.tasks.await
import java.net.URLDecoder
import java.nio.charset.StandardCharsets

class AuthRepository(
    private val auth: FirebaseAuth,
    private val firestore: FirebaseFirestore,
    private val context: Context
) {

    val currentUser: FirebaseUser? get() = auth.currentUser

    suspend fun syncUserOnAuthSuccess(user: FirebaseUser, countryCode: String) {
        val userDocRef = firestore.collection("users").document(user.uid)
        val snapshot = userDocRef.get().await()

        if (!snapshot.exists()) {
            val userData = hashMapOf(
                "uid" to user.uid,
                "displayName" to (user.displayName ?: "Striker_${user.uid.take(4)}"),
                "email" to (user.email ?: ""),
                "photoUrl" to (user.photoUrl?.toString() ?: ""),
                "country" to countryCode,
                "totalPoints" to 0L,
                "currentStreak" to 0,
                "bestStreak" to 0,
                "referredBy" to (extractPendingReferralCode() ?: ""),
                "createdAt" to FieldValue.serverTimestamp()
            )
            userDocRef.set(userData, SetOptions.merge()).await()
        } else if (!snapshot.contains("referredBy")) {
            // Misafirken tahmin yapan kullanicinin belgesi zaten vardir
            userDocRef.set(
                mapOf("referredBy" to (extractPendingReferralCode() ?: "")),
                SetOptions.merge()
            ).await()
        }
        // Bonus puani backend (score_calculator.py) verir; kurallar istemcinin puan yazmasini reddeder.
    }

    /** Hesap silme: kullanicinin tahminlerini, gonderilerini ve profil belgesini siler. */
    suspend fun deleteUserData(uid: String) {
        val preds = firestore.collection("predictions").whereEqualTo("userId", uid).get().await()
        val posts = firestore.collection("feed_posts").whereEqualTo("authorId", uid).get().await()
        (preds.documents + posts.documents).chunked(400).forEach { chunk ->
            val batch = firestore.batch()
            chunk.forEach { batch.delete(it.reference) }
            batch.commit().await()
        }
        firestore.collection("users").document(uid).delete().await()
    }

    private suspend fun extractPendingReferralCode(): String? = withTimeoutOrNull(3_000) {
        suspendCancellableCoroutine { continuation ->
            val client = InstallReferrerClient.newBuilder(context).build()
            continuation.invokeOnCancellation { client.endConnection() }
            client.startConnection(object : InstallReferrerStateListener {
                override fun onInstallReferrerSetupFinished(responseCode: Int) {
                    val code = runCatching {
                        if (responseCode != InstallReferrerClient.InstallReferrerResponse.OK) return@runCatching null
                        // URL formatı: ref_code=ABC123
                        URLDecoder.decode(client.installReferrer.installReferrer, StandardCharsets.UTF_8.name())
                            .split("&")
                            .firstOrNull { it.startsWith("ref_code=") }
                            ?.substringAfter("=")
                    }.getOrNull()
                    client.endConnection()
                    if (continuation.isActive) continuation.resume(code)
                }

                override fun onInstallReferrerServiceDisconnected() {
                    if (continuation.isActive) continuation.resume(null)
                }
            })
        }
    }
}
