# CM5-specific integration, without changing other RK3576 products.
PRODUCT_PACKAGES += CM5SmartDock CM5Display
# This SDK ships the XML without a matching prebuilt module.
PRODUCT_COPY_FILES += \
    frameworks/native/data/etc/android.software.freeform_window_management.xml:$(TARGET_COPY_OUT_SYSTEM)/etc/permissions/android.software.freeform_window_management.xml
DEVICE_PACKAGE_OVERLAYS += $(LOCAL_PATH)/overlay

# Expose EDID modes and choose the monitor's preferred timing on a clean install.
PRODUCT_VENDOR_PROPERTIES += \
    vendor.hwc.enable_display_configs=true \
    persist.vendor.resolution.HDMI-A-1=Auto \
    persist.vendor.resolution.DP-1=Auto

ifneq ($(filter userdebug eng,$(TARGET_BUILD_VARIANT)),)
PRODUCT_COPY_FILES += \
    $(LOCAL_PATH)/desktop/init.cm5-desktop.rc:$(TARGET_COPY_OUT_SYSTEM_EXT)/etc/init/init.cm5-desktop.rc \
    $(LOCAL_PATH)/desktop/cm5-desktop-init.sh:$(TARGET_COPY_OUT_SYSTEM_EXT)/bin/cm5-desktop-init.sh \
    $(LOCAL_PATH)/desktop/preferences.xml:$(TARGET_COPY_OUT_SYSTEM_EXT)/etc/cm5-desktop/preferences.xml
endif
