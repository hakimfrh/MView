import 'package:flutter/material.dart';
import 'package:get/get.dart';
import 'package:google_fonts/google_fonts.dart';
import 'app/routes/app_pages.dart';
import 'app/core/services/notification_service.dart';
import 'app/core/services/bluetooth_service.dart';
import 'app/core/services/graphic_settings_service.dart';

void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  // Cegah error jaringan jika perangkat offline / tidak terhubung internet
  GoogleFonts.config.allowRuntimeFetching = false;
  await Get.put(GraphicSettingsService()).init();
  await Get.put(NotificationService()).init();
  await Get.put(BluetoothService()).init();
  runApp(
    GetMaterialApp(
      title: "MView Connect",
      initialRoute: AppPages.initial,
      getPages: AppPages.routes,
      theme: ThemeData(
        brightness: Brightness.light,
        scaffoldBackgroundColor: const Color(0xFFF5F5F5),
        primaryColor: Colors.blue,
        appBarTheme: const AppBarTheme(
          backgroundColor: Colors.transparent,
          elevation: 0,
          iconTheme: IconThemeData(color: Colors.blue),
          titleTextStyle: TextStyle(color: Colors.blue, fontSize: 20, fontWeight: FontWeight.w600),
        ),
        textTheme: GoogleFonts.poppinsTextTheme(
          ThemeData.light().textTheme,
        ),
        colorScheme: const ColorScheme.light(
          primary: Colors.blue,
          secondary: Colors.blueGrey,
        ),
      ),
      debugShowCheckedModeBanner: false,
    ),
  );
}
