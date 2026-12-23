# Perfil próprio; requer mkimg.base.sh e mkimg.standard.sh oficiais.
profile_minixp() {
    profile_standard
    title="MiniXP Nativo — candidata de teste"
    desc="Alpine x86, IceWM e Terminal nativos. Sessão live em RAM."
    profile_abbrev="minixp"
    arch="x86"
    image_name="minixp-nativo"
    kernel_flavors="lts"
    kernel_addons=""
    boot_addons=""
    # Primeiro alvo: BIOS legado. Não anunciar UEFI/Secure Boot.
    grub_mod=""
    modloop_sign=yes
    apks="alpine-base openrc dhcpcd ca-certificates e2fsprogs eudev-openrc dbus-openrc lightdm-openrc udev-init-scripts xorg-server xinit xf86-input-libinput xf86-video-vesa mesa-dri-gallium icewm xterm font-dejavu setxkbmap xkeyboard-config dbus lightdm lightdm-gtk-greeter python3 eudev alpine-conf py3-pyftpdlib openssl"
    hostname="minixp-nativo"
    apkovl="${MINIXP_APKOVL_SCRIPT:?defina MINIXP_APKOVL_SCRIPT}"
}
