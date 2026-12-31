"""
i18n.py - English / Turkish localisation for the wheel control GUI.

Dictionary-based (no Qt .ts toolchain needed). The active language is
persisted to gui/config.json and can be switched live from the UI; callers
subscribe to `changed` to rebuild their text.

Usage:
    import i18n
    i18n.t("connect")            -> "Connect" / "Bağlan"
    i18n.t("connected_to", port) -> positional args via {0}
    i18n.changed.connect(...)    -> fired on language switch
"""
from __future__ import annotations

import json
import os

from PySide6.QtCore import QObject, Signal

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(HERE, "config.json")

LANG_NAMES = {"en": "English", "tr": "Türkçe"}
_current = "en"


class _Emitter(QObject):
    changed = Signal()


emitter = _Emitter()
changed = emitter.changed


STRINGS: dict[str, dict[str, str]] = {
    "en": {
        # branding / window
        "app_name": "Wheel Control",
        "app_sub": "Arduino FFB Wheel",
        # top bar
        "port": "Port",
        "rescan_ports": "Rescan ports",
        "connect": "Connect",
        "disconnect": "Disconnect",
        "offline": "Offline",
        "connected": "Connected",
        "error": "Error",
        "fw_label": "fw: —",
        "language": "Language",
        # tabs
        "tab_dashboard": "Dashboard",
        "tab_ffb": "Force Feedback",
        "tab_calibration": "Calibration",
        "tab_profiles": "Profiles",
        "tab_system": "System",
        # dashboard
        "steering": "Steering",
        "live_inputs": "Live inputs",
        "ffb_monitor": "FFB monitor",
        "ffb_idle": "FFB monitor idle",
        "hid_not_connected": "HID: not connected",
        "enc_z": "Z / center",
        # ffb tab
        "ffb_gains": "Force feedback gains",
        "desktop_effects": "Desktop effects",
        "motor_driver": "Motor driver (PWM / DAC)",
        "actions": "Actions",
        "apply_gains": "Apply all gains",
        "save_eeprom": "Save to EEPROM",
        "load_defaults": "Load defaults",
        "effect_constant": "Constant",
        "effect_spring": "Spring",
        "effect_damper": "Damper",
        "effect_friction": "Friction",
        "effect_periodic": "Periodic",
        "effect_inertia": "Inertia",
        "effect_ramp": "Ramp",
        "effect_custom": "Custom",
        "pwm_fast": "Fast PWM 8kHz (default)",
        "pwm_slow": "Slow PWM",
        "pwm_dir": "PWM ± direction",
        "pwm_050100": "PWM 0-50-100",
        "pwm_rcm": "RCM",
        "pwm_dac_dir": "DAC ±",
        "pwm_dac_plusdir": "DAC + direction",
        "pwm_dac_050100": "DAC 0-50-100",
        # FFB field labels
        "ffb_rotation": "Rotation",
        "ffb_general": "General gain",
        "ffb_damper": "Damper gain",
        "ffb_friction": "Friction gain",
        "ffb_constant": "Constant gain",
        "ffb_periodic": "Periodic gain",
        "ffb_spring": "Spring gain",
        "ffb_inertia": "Inertia gain",
        "ffb_center": "Centering gain",
        "ffb_stop": "Stop gain",
        "ffb_mintorque": "Min torque PWM",
        "ffb_balance": "FFB balance L/R",
        # calibration tab
        "rotary_encoder": "Rotary encoder",
        "rotation_lock": "Rotation lock",
        "counts_per_rev": "Counts per rev (CPR)",
        "set_cpr": "Set CPR",
        "recenter": "Re-center wheel",
        "reset_zindex": "Reset Z-index",
        "calibrate_encoder": "Calibrate rotary encoder",
        "pedals": "Pedals",
        "recalib_pedals": "Recalibrate pedals",
        "shifter_loadcell": "Shifter / load cell",
        "brake_loadcell": "Brake load cell",
        "set": "Set",
        "minus_one_deg": "−1°",
        "plus_one_deg": "+1°",
        # profiles tab
        "pc_profiles": "PC profiles (64 slots)",
        "profile_n": "Profile {0}",
        "save": "Save",
        "load": "Load",
        "wheel_memory": "Wheel memory",
        "save_all_eeprom": "Save all to EEPROM",
        "read_settings": "Read settings from wheel",
        "read_firmware": "Read firmware version",
        # system tab
        "fw_capabilities": "Firmware capabilities",
        "connect_to_read_fw": "Connect to read firmware options.",
        "serial_utilities": "Serial utilities",
        "read_buffer": "Read serial buffer",
        "clear_buffer": "Clear serial buffer",
        "show_info": "Show device info",
        "activity": "Activity",
        "events_placeholder": "Events will appear here…",
        # dialogs / messages
        "no_port": "No port",
        "select_com_first": "Select a COM port first.",
        "about": "About",
        "ok": "OK",
        "cancel": "Cancel",
        # log messages
        "log_connected_to": "Connected to {0}.",
        "log_disconnected": "Disconnected.",
        "log_fw_read": "Firmware {0} ({1} options).",
        "log_error": "Error: {0}",
        "log_gains_applied": "Applied FFB gains.",
        "log_pwm_mode": "PWM mode → index {0}.",
        "log_eeprom_saved": "Saved to EEPROM.",
        "log_eeprom_failed": "EEPROM save failed.",
        "log_defaults_loaded": "Loaded default settings (not yet applied).",
        "log_cpr_set": "CPR set.",
        "log_cpr_failed": "CPR set failed.",
        "log_recenter": "Re-center wheel → {0}",
        "log_zindex_reset": "Z-index reset.",
        "log_zindex_unsupported": "No Z-index support.",
        "log_encoder_cal": "Encoder calibration triggered.",
        "log_pedal_recal": "Pedal recalibration.",
        "log_pedal_started": "Recalibration started.",
        "log_loadcell_set": "Load cell set.",
        "log_loadcell_failed": "Load cell set failed.",
        "log_profile_saved": "Saved profile {0}.",
        "log_profile_notfound": "Profile {0} not found.",
        "log_profile_loaded": "Loaded profile {0} (not yet applied).",
        "log_settings": "Settings: {0}",
        "log_buffer_cleared": "Serial buffer cleared.",
        "log_app_info": "App: {0} / {1}",
        "log_fw_info": "Firmware: {0}",
        "log_rot_cpr": "Rotation: {0}°  CPR: {1}",
        "log_port_info": "Port: {0}",
        "fw_options_header": "Firmware {0}",

        # --- legit-app chrome -------------------------------------------
        "menu_file": "File",
        "menu_view": "View",
        "menu_language": "Language",
        "menu_help": "Help",
        "mi_rescan": "Rescan ports",
        "mi_connect": "Connect",
        "mi_disconnect": "Disconnect",
        "mi_exit": "Exit",
        "mi_about": "About Wheel Control",
        "sb_ready": "Ready",
        "sb_connected": "Connected · {0} · {1}",
        "sb_offline": "No wheel connected",
        "empty_title": "No wheel connected",
        "empty_body": "Plug your wheel into a USB port, pick its COM port\nabove, then click Connect. Your settings will load automatically.",
        "empty_step1": "1.  Connect the wheel via USB",
        "empty_step2": "2.  Select the COM port in the toolbar",
        "empty_step3": "3.  Click Connect",
        "about_version": "Version {0}",
        "about_body": "Force-feedback configuration and live diagnostics\nfor the Arduino FFB wheel.",
        "about_copyright": "Copyright © 2026 · Released under the MIT License",
        "about_proto": "Serial protocol compatible with firmware v220 – v250",
        "tip_connect": "Connect to the wheel over its serial configuration port",
        "tip_rescan": "Rescan for available COM ports",
        "tip_language": "Change the interface language",
        "tip_apply": "Send all force-feedback settings to the wheel",
        "tip_save": "Save the current settings to the wheel's memory",
        "tip_defaults": "Restore the factory default settings",
    },
    "tr": {
        "app_name": "Wheel Control",
        "app_sub": "Arduino FFB Wheel",
        "port": "Port",
        "rescan_ports": "Portları tara",
        "connect": "Bağlan",
        "disconnect": "Bağlantıyı kes",
        "offline": "Çevrimdışı",
        "connected": "Bağlı",
        "error": "Hata",
        "fw_label": "fw: —",
        "language": "Dil",
        "tab_dashboard": "Gösterge Paneli",
        "tab_ffb": "Kayıt Geri Besleme",
        "tab_calibration": "Kalibrasyon",
        "tab_profiles": "Profiller",
        "tab_system": "Sistem",
        "steering": "Direksiyon",
        "live_inputs": "Canlı Girişler",
        "ffb_monitor": "FFB monitörü",
        "ffb_idle": "FFB monitörü boşta",
        "hid_not_connected": "HID: bağlı değil",
        "enc_z": "Z / merkez",
        "ffb_gains": "Kayıt gerilime kazandı",
        "desktop_effects": "Masaüstü efektleri",
        "motor_driver": "Motor sürücü (PWM / DAC)",
        "actions": "İşlemler",
        "apply_gains": "Tüm kazandı uygula",
        "save_eeprom": "EEPROM'a kaydet",
        "load_defaults": "Varsayılanları yükle",
        "effect_constant": "Sabit",
        "effect_spring": "Yay",
        "effect_damper": "Sönüm",
        "effect_friction": "Sürtünme",
        "effect_periodic": "Periyodik",
        "effect_inertia": "Eylemsizlik",
        "effect_ramp": "Rampa",
        "effect_custom": "Özel",
        "pwm_fast": "Hızlı PWM 8kHz (varsayılan)",
        "pwm_slow": "Yavaş PWM",
        "pwm_dir": "PWM ± yön",
        "pwm_050100": "PWM 0-50-100",
        "pwm_rcm": "RCM",
        "pwm_dac_dir": "DAC ±",
        "pwm_dac_plusdir": "DAC + yön",
        "pwm_dac_050100": "DAC 0-50-100",
        "ffb_rotation": "Dönüş",
        "ffb_general": "Genel kazanç",
        "ffb_damper": "Sönüm kazancı",
        "ffb_friction": "Sürtünme kazancı",
        "ffb_constant": "Sabit kazanç",
        "ffb_periodic": "Periyodik kazanç",
        "ffb_spring": "Yay kazancı",
        "ffb_inertia": "Eylemsizlik kazancı",
        "ffb_center": "Merkezleme kazancı",
        "ffb_stop": "Durma kazancı",
        "ffb_mintorque": "Min tork PWM",
        "ffb_balance": "FFB dengesi L/R",
        "rotary_encoder": "Döner encoder",
        "rotation_lock": "Dönüş kilidi",
        "counts_per_rev": "Tur başına sayı (CPR)",
        "set_cpr": "CPR ayarla",
        "recenter": "Direksiyonu merkeze al",
        "reset_zindex": "Z-indeks sıfırla",
        "calibrate_encoder": "Encoder'ı kalibre et",
        "pedals": "Pedallar",
        "recalib_pedals": "Pedalları yeniden kalibre et",
        "shifter_loadcell": "Vites / yük hücresi",
        "brake_loadcell": "Fren yük hücresi",
        "set": "Ayarla",
        "minus_one_deg": "−1°",
        "plus_one_deg": "+1°",
        "pc_profiles": "PC profilleri (64 yuva)",
        "profile_n": "Profil {0}",
        "save": "Kaydet",
        "load": "Yükle",
        "wheel_memory": "Direksiyon hafızası",
        "save_all_eeprom": "Tümünü EEPROM'a kaydet",
        "read_settings": "Ayarları direksiyondan oku",
        "read_firmware": "Yazılım sürümünü oku",
        "fw_capabilities": "Yazılım yetenekleri",
        "connect_to_read_fw": "Yazılım seçeneklerini okumak için bağlan.",
        "serial_utilities": "Seri araçlar",
        "read_buffer": "Seri tamponu oku",
        "clear_buffer": "Seri tamponu temizle",
        "show_info": "Cihaz bilgisini göster",
        "activity": "Etkinlik",
        "events_placeholder": "Olaylar burada görünür…",
        "no_port": "Port yok",
        "select_com_first": "Önce bir COM portu seçin.",
        "about": "Hakkında",
        "ok": "Tamam",
        "cancel": "İptal",
        "log_connected_to": "{0} bağlantı kuruldu.",
        "log_disconnected": "Bağlantı kesildi.",
        "log_fw_read": "Yazılım {0} ({1} seçenek).",
        "log_error": "Hata: {0}",
        "log_gains_applied": "FFB kazandı uygulandı.",
        "log_pwm_mode": "PWM modu → indeks {0}.",
        "log_eeprom_saved": "EEPROM'a kaydedildi.",
        "log_eeprom_failed": "EEPROM kaydı başarısız.",
        "log_defaults_loaded": "Varsayılan ayarlar yüklendi (henüz uygulanmadı).",
        "log_cpr_set": "CPR ayarlandı.",
        "log_cpr_failed": "CPR ayarı başarısız.",
        "log_recenter": "Direksiyon merkeze alındı → {0}",
        "log_zindex_reset": "Z-indeks sıfırlandı.",
        "log_zindex_unsupported": "Z-indeks desteği yok.",
        "log_encoder_cal": "Encoder kalibrasyonu başlatıldı.",
        "log_pedal_recal": "Pedal yeniden kalibrasyonu.",
        "log_pedal_started": "Yeniden kalibrasyon başladı.",
        "log_loadcell_set": "Yük hücresi ayarlandı.",
        "log_loadcell_failed": "Yük hücresi ayarı başarısız.",
        "log_profile_saved": "Profil {0} kaydedildi.",
        "log_profile_notfound": "Profil {0} bulunamadı.",
        "log_profile_loaded": "Profil {0} yüklendi (henüz uygulanmadı).",
        "log_settings": "Ayarlar: {0}",
        "log_buffer_cleared": "Seri tamponu temizlendi.",
        "log_app_info": "Uygulama: {0} / {1}",
        "log_fw_info": "Yazılım: {0}",
        "log_rot_cpr": "Dönüş: {0}°  CPR: {1}",
        "log_port_info": "Port: {0}",
        "fw_options_header": "Yazılım {0}",

        # --- legit-app chrome -------------------------------------------
        "menu_file": "Dosya",
        "menu_view": "Görünüm",
        "menu_language": "Dil",
        "menu_help": "Yardım",
        "mi_rescan": "Portları tara",
        "mi_connect": "Bağlan",
        "mi_disconnect": "Bağlantıyı kes",
        "mi_exit": "Çıkış",
        "mi_about": "Wheel Control Hakkında",
        "sb_ready": "Hazır",
        "sb_connected": "Bağlı · {0} · {1}",
        "sb_offline": "Direksiyon bağlı değil",
        "empty_title": "Direksiyon bağlı değil",
        "empty_body": "Direksiyonunuzu bir USB portuna takın, yukarıdan\nCOM portunu seçin ve Bağlan'a tıklayın. Ayarlarınız otomatik yüklenecek.",
        "empty_step1": "1.  Direksiyonu USB ile bağlayın",
        "empty_step2": "2.  Araç çubuğunda COM portunu seçin",
        "empty_step3": "3.  Bağlan'a tıklayın",
        "about_version": "Sürüm {0}",
        "about_body": "Arduino FFB direksiyonu için kayıt gerilime yapılandırma\nve canlı teşhis.",
        "about_copyright": "Telif © 2026 · MIT Lisansı ile yayınlandı",
        "about_proto": "v220 – v250 yazılımları ile seri protokol uyumlu",
        "tip_connect": "Direksiyona seri yapılandırma portu üzerinden bağlan",
        "tip_rescan": "Kullanılabilir COM portlarını tara",
        "tip_language": "Arayüz dilini değiştir",
        "tip_apply": "Tüm kayıt gerilime ayarlarını direksiyona gönder",
        "tip_save": "Geçerli ayarları direksiyonun hafızasına kaydet",
        "tip_defaults": "Fabrika varsayılan ayarlarını geri yükle",
    },
}


def load() -> None:
    """Read the saved language from config.json (if present)."""
    global _current
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        lang = cfg.get("language", "en")
        if lang in STRINGS:
            _current = lang
    except Exception:
        pass


def _save() -> None:
    try:
        cfg = {}
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                cfg = json.load(f)
        cfg["language"] = _current
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
    except Exception:
        pass


def get_language() -> str:
    return _current


def set_language(lang: str) -> None:
    global _current
    if lang in STRINGS and lang != _current:
        _current = lang
        _save()
        emitter.changed.emit()


def t(key: str, *args) -> str:
    """Translate `key` into the active language; format with positional args."""
    table = STRINGS.get(_current, STRINGS["en"])
    text = table.get(key) or STRINGS["en"].get(key) or key
    if args:
        try:
            return text.format(*args)
        except Exception:
            return text
    return text