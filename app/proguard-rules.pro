# ProGuard / R8 rules for AntiTinder Consumer App
# Flutter embedding
-keep class io.flutter.app.** { *; }
-keep class io.flutter.plugin.** { *; }
-keep class io.flutter.util.** { *; }
-keep class io.flutter.view.** { *; }
-keep class io.flutter.** { *; }
-keep class io.flutter.plugins.** { *; }
-keep class io.flutter.embedding.** { *; }

# FlutterMultiDexApplication
-keep class io.flutter.embedding.engine.loader.FlutterLoader { *; }
-keep class io.flutter.util.PathUtils { *; }

# Kotlin
-keep class kotlin.** { *; }
-keep class kotlinx.** { *; }
-dontwarn kotlin.**

# paho-mqtt (if used natively)
-keep class org.eclipse.paho.** { *; }
-dontwarn org.eclipse.paho.**

# Keep app entry points
-keep class com.antitinder.consumerapp.** { *; }

# General Android
-keepattributes *Annotation*
-keepattributes Signature
-keepattributes InnerClasses
-keepattributes EnclosingMethod
