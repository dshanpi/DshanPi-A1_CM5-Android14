# DshanPi A1 CM5 Android 14
BUILD_WITH_GO_OPT := false
BOARD_BUILD_GKI := false
DEVICE_IS_64BIT_ONLY := true
include device/rockchip/rk3576/BoardConfig.mk
ifeq ($(CM5_BOARD_MODE),pcie1)
PRODUCT_KERNEL_DTS := rk3576-dshanpi-cm5-pcie1-android
else
PRODUCT_KERNEL_DTS := rk3576-dshanpi-cm5-android
endif
# Android concatenates every *.dtb in this directory into boot/recovery.
# Stage exactly the selected board DTB, not both mutually exclusive variants.
BOARD_PREBUILT_DTBIMAGE_DIR = $(PRODUCT_KERNEL_PATH)/cm5-dtb
BOARD_HS_ETHERNET := true
BOARD_GRAVITY_SENSOR_SUPPORT := false
BOARD_GYROSCOPE_SENSOR_SUPPORT := false
BOARD_COMPASS_SENSOR_SUPPORT := false
BOARD_PROXIMITY_SENSOR_SUPPORT := false
BOARD_LIGHT_SENSOR_SUPPORT := false
BOARD_GSENSOR_MXC6655XA_SUPPORT := false
BOARD_SEPOLICY_DIRS += $(TARGET_DEVICE_DIR)/sepolicy
