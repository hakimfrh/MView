import 'package:get/get.dart';
import '../controllers/main_layout_controller.dart';
import '../../dashboard/controllers/dashboard_controller.dart';
import '../../preview/controllers/preview_controller.dart';
import '../../settings/controllers/settings_controller.dart';

class MainLayoutBinding extends Bindings {
  @override
  void dependencies() {
    Get.lazyPut<MainLayoutController>(() => MainLayoutController());
    Get.lazyPut<DashboardController>(() => DashboardController());
    Get.lazyPut<PreviewController>(() => PreviewController());
    Get.lazyPut<SettingsController>(() => SettingsController());
  }
}
