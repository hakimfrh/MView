import 'package:get/get.dart';
import '../modules/main_layout/bindings/main_layout_binding.dart';
import '../modules/main_layout/views/main_layout_view.dart';
import '../modules/dashboard/bindings/dashboard_binding.dart';
import '../modules/dashboard/views/dashboard_view.dart';
import '../modules/preview/bindings/preview_binding.dart';
import '../modules/preview/views/preview_view.dart';
import '../modules/settings/bindings/settings_binding.dart';
import '../modules/settings/views/settings_view.dart';
import '../modules/settings/controllers/graphic_settings_controller.dart';
import '../modules/settings/views/graphic_settings_view.dart';

part 'app_routes.dart';

class AppPages {
  static const initial = Routes.mainRoute;

  static final routes = [
    GetPage(
      name: Routes.mainRoute,
      page: () => const MainLayoutView(),
      binding: MainLayoutBinding(),
    ),
    GetPage(
      name: Routes.dashboard,
      page: () => const DashboardView(),
      binding: DashboardBinding(),
    ),
    GetPage(
      name: Routes.preview,
      page: () => const PreviewView(),
      binding: PreviewBinding(),
    ),
    GetPage(
      name: Routes.settings,
      page: () => const SettingsView(),
      binding: SettingsBinding(),
    ),
    GetPage(
      name: Routes.graphicSettings,
      page: () => const GraphicSettingsView(),
      binding: BindingsBuilder(() {
        Get.lazyPut<GraphicSettingsController>(() => GraphicSettingsController());
      }),
    ),
  ];
}
