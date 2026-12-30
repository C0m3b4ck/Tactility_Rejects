#pragma once

#ifdef ESP_PLATFORM
#include <sdkconfig.h>
#endif

#define TT_CONFIG_FORCE_ONSCREEN_KEYBOARD false // for development/debug purposes

#ifdef ESP_PLATFORM
#define TT_FEATURE_SCREENSHOT_ENABLED (CONFIG_LV_USE_SNAPSHOT == 1 && CONFIG_SPIRAM_USE_MALLOC == 1)
#else // Sim
#define TT_FEATURE_SCREENSHOT_ENABLED true
#endif

// The app partition of devices with 4 MB flash has no space for it
#ifdef CONFIG_ESPTOOLPY_FLASHSIZE_4MB
#define TT_FEATURE_AUTOMATRON_ENABLED false
#else
#define TT_FEATURE_AUTOMATRON_ENABLED true
#endif

// Size profile feature gates: see Buildscripts/size-profiles/ and the TT_FEATURE_* options in
// Tactility/Kconfig. Kconfig leaves an option that is set to 'n' out of sdkconfig.h, and the
// simulator and tests have no sdkconfig.h at all, so every gate that is not defined ends up
// defined here: 0 on ESP-IDF builds (the option was disabled or defaulted off), 1 outside
// ESP-IDF, where every feature is on because the simulator is a development tool, not a
// size-optimized firmware. That keeps '#if CONFIG_TT_FEATURE_X' well-defined everywhere,
// including in builds that compile with -Wundef.
#ifdef ESP_PLATFORM
#ifndef CONFIG_TT_FEATURE_MESH
#define CONFIG_TT_FEATURE_MESH 0
#endif
#ifndef CONFIG_TT_FEATURE_BLUETOOTH
#define CONFIG_TT_FEATURE_BLUETOOTH 0
#endif
#ifndef CONFIG_TT_FEATURE_NFC
#define CONFIG_TT_FEATURE_NFC 0
#endif
#ifndef CONFIG_TT_FEATURE_GPS
#define CONFIG_TT_FEATURE_GPS 0
#endif
#ifndef CONFIG_TT_FEATURE_APPHUB
#define CONFIG_TT_FEATURE_APPHUB 0
#endif
#ifndef CONFIG_TT_FEATURE_DEVELOPMENT
#define CONFIG_TT_FEATURE_DEVELOPMENT 0
#endif
#ifndef CONFIG_TT_FEATURE_SOUND
#define CONFIG_TT_FEATURE_SOUND 0
#endif
#else // Sim
#define CONFIG_TT_FEATURE_MESH 1
#define CONFIG_TT_FEATURE_BLUETOOTH 1
#define CONFIG_TT_FEATURE_NFC 1
#define CONFIG_TT_FEATURE_GPS 1
#define CONFIG_TT_FEATURE_APPHUB 1
#define CONFIG_TT_FEATURE_DEVELOPMENT 1
#define CONFIG_TT_FEATURE_SOUND 1
#endif
