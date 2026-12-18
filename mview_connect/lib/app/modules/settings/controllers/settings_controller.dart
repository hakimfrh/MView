import 'package:get/get.dart';
import '../../../core/services/notification_service.dart';
import '../../../core/services/bluetooth_service.dart';

class SettingsController extends GetxController {
  final NotificationService _notificationService = Get.find<NotificationService>();
  final BluetoothService _bluetoothService = Get.find<BluetoothService>();

  final enableNavigation = true.obs;
  final enableMediaController = true.obs;

  RxBool get isDetailedViewMode => _notificationService.isDetailedViewMode;
  RxBool get isSilentNotification => _notificationService.isSilentNotification;

  // Stream FPS & Debug Switches
  RxInt get streamFps => _bluetoothService.streamFps;
  RxInt get backgroundFps => _bluetoothService.backgroundFps;
  RxBool get showCanvasData => _bluetoothService.showCanvasData;
  RxBool get showLastCommand => _bluetoothService.showLastCommand;

  void toggleNavigation(bool value) {
    enableNavigation.value = value;
  }

  void toggleMediaController(bool value) {
    enableMediaController.value = value;
  }

  void toggleDetailedViewMode(bool value) {
    _notificationService.setDetailedViewMode(value);
  }

  void toggleSilentNotification(bool value) {
    _notificationService.setSilentNotification(value);
  }

  void setStreamFps(int value) {
    _bluetoothService.setStreamFps(value);
  }

  void setBackgroundFps(int value) {
    _bluetoothService.setBackgroundFps(value);
  }

  void toggleShowCanvasData(bool value) {
    _bluetoothService.setShowCanvasData(value);
  }

  void toggleShowLastCommand(bool value) {
    _bluetoothService.setShowLastCommand(value);
  }
}
