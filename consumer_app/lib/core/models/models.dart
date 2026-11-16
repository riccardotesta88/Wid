/// AntiTinder Consumer App — Data Models
/// Modelli tipizzati per le risposte API

// ─────────────────────────────────────────────────────────────────────────────
// TAG
// ─────────────────────────────────────────────────────────────────────────────

class Tag {
  final String id;
  final String name;
  final String displayName;
  final String category;
  final String emoji;

  const Tag({
    required this.id,
    required this.name,
    required this.displayName,
    required this.category,
    required this.emoji,
  });

  factory Tag.fromJson(Map<String, dynamic> j) => Tag(
        id: j['id'] as String,
        name: j['name'] as String,
        displayName: j['display_name'] as String,
        category: j['category'] as String,
        emoji: j['emoji'] as String? ?? '',
      );
}

// ─────────────────────────────────────────────────────────────────────────────
// PROFILE
// ─────────────────────────────────────────────────────────────────────────────

class UserProfile {
  final String id;
  final String displayName;
  final String? bio;
  final int? age;
  final int photoBlurLevel;
  final String? photoUrl;
  final List<Tag> tags;
  final bool radarActive;
  final int wipeCount;

  const UserProfile({
    required this.id,
    required this.displayName,
    this.bio,
    this.age,
    required this.photoBlurLevel,
    this.photoUrl,
    required this.tags,
    required this.radarActive,
    required this.wipeCount,
  });

  factory UserProfile.fromJson(Map<String, dynamic> j) => UserProfile(
        id: j['id'] as String,
        displayName: j['display_name'] as String,
        bio: j['bio'] as String?,
        age: j['age'] as int?,
        photoBlurLevel: j['photo_blur_level'] as int? ?? 100,
        photoUrl: j['photo_url'] as String?,
        tags: (j['tags'] as List? ?? []).map((t) => Tag.fromJson(t)).toList(),
        radarActive: j['radar_active'] as bool? ?? false,
        wipeCount: j['wipe_count'] as int? ?? 0,
      );
}

// ─────────────────────────────────────────────────────────────────────────────
// RADAR SESSION
// ─────────────────────────────────────────────────────────────────────────────

class RadarSessionModel {
  final String sessionId;
  final double affinity;
  final List<Tag> sharedTags;
  final double? distanceMeters;
  final String status;

  const RadarSessionModel({
    required this.sessionId,
    required this.affinity,
    required this.sharedTags,
    this.distanceMeters,
    required this.status,
  });

  factory RadarSessionModel.fromJson(Map<String, dynamic> j) => RadarSessionModel(
        sessionId: j['session_id'] as String,
        affinity: (j['affinity'] as num).toDouble(),
        sharedTags: (j['shared_tags'] as List? ?? [])
            .map((t) => Tag.fromJson(t as Map<String, dynamic>))
            .toList(),
        distanceMeters: (j['distance_meters'] as num?)?.toDouble(),
        status: j['status'] as String? ?? 'shown',
      );
}

// ─────────────────────────────────────────────────────────────────────────────
// CHAT SESSION
// ─────────────────────────────────────────────────────────────────────────────

class ChatOtherUser {
  final String displayName;
  final int? age;
  final String? bio;
  final bool photoAvailable;

  const ChatOtherUser({
    required this.displayName,
    this.age,
    this.bio,
    required this.photoAvailable,
  });

  factory ChatOtherUser.fromJson(Map<String, dynamic> j) => ChatOtherUser(
        displayName: j['display_name'] as String? ?? '???',
        age: j['age'] as int?,
        bio: j['bio'] as String?,
        photoAvailable: j['photo_available'] as bool? ?? false,
      );
}

class ChatSessionModel {
  final String sessionId;
  final String status;
  final int blurLevel;
  final ChatOtherUser? otherUser;
  final int charsSent;
  final double bleCopresenceMinutes;
  final DateTime createdAt;

  const ChatSessionModel({
    required this.sessionId,
    required this.status,
    required this.blurLevel,
    this.otherUser,
    required this.charsSent,
    required this.bleCopresenceMinutes,
    required this.createdAt,
  });

  factory ChatSessionModel.fromJson(Map<String, dynamic> j) => ChatSessionModel(
        sessionId: j['session_id'] as String,
        status: j['status'] as String? ?? 'active',
        blurLevel: j['blur_level'] as int? ?? 100,
        otherUser: j['other_user'] != null
            ? ChatOtherUser.fromJson(j['other_user'] as Map<String, dynamic>)
            : null,
        charsSent: j['chars_sent'] as int? ?? 0,
        bleCopresenceMinutes: (j['ble_copresence_minutes'] as num?)?.toDouble() ?? 0,
        createdAt: DateTime.tryParse(j['created_at'] as String? ?? '') ?? DateTime.now(),
      );

  /// Percentuale di sblocco (0-100)
  int get unlockPercent => 100 - blurLevel;

  /// Prossimo step di sblocco in caratteri
  int get charsToNextUnlock {
    const step = 500;
    return step - (charsSent % step);
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// COUPON
// ─────────────────────────────────────────────────────────────────────────────

class CouponModel {
  final String couponId;
  final int discountPercentage;
  final String description;
  final String expiresAt;
  final String qrCodeBase64;
  final String merchantName;
  final String merchantAddress;

  const CouponModel({
    required this.couponId,
    required this.discountPercentage,
    required this.description,
    required this.expiresAt,
    required this.qrCodeBase64,
    required this.merchantName,
    required this.merchantAddress,
  });

  factory CouponModel.fromJson(Map<String, dynamic> j) => CouponModel(
        couponId: j['coupon_id'] as String,
        discountPercentage: j['discount_percentage'] as int? ?? 0,
        description: j['description'] as String? ?? '',
        expiresAt: j['expires_at'] as String? ?? '',
        qrCodeBase64: j['qr_code_base64'] as String? ?? '',
        merchantName: (j['merchant'] as Map?)?['name'] as String? ?? '',
        merchantAddress: (j['merchant'] as Map?)?['address'] as String? ?? '',
      );
}
