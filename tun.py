"""
tun.py — 建立 / 開啟 Linux TUN 虛擬網卡
"""
import os
import fcntl
import struct

# ---- 常數(來自 <linux/if_tun.h>,主流 x86-64 / arm64 Linux 適用) ----
TUNSETIFF = 0x400454CA   # ioctl request 編號
IFF_TUN   = 0x0001       # TUN 模式:處理 Layer-3「IP 封包」(不含乙太框頭)
IFF_TAP   = 0x0002       # TAP 模式:處理 Layer-2 乙太框(本專案不用)
IFF_NO_PI = 0x1000       # 不要在每個封包前加 4 bytes packet info,拿到「乾淨 IP 封包」


def create_tun(dev_name: str = "tun0") -> int:
    # 1) 開啟 TUN 字元裝置;O_RDWR 表示要讀也要寫。
    tun_fd = os.open("/dev/net/tun", os.O_RDWR)

    # 2) 組 ifreq:前 16 bytes 介面名稱(不足補 0),後 2 bytes flags(unsigned short)。
    ifr = struct.pack("16sH", dev_name.encode("ascii"), IFF_TUN | IFF_NO_PI)

    # 3) ioctl 把介面建立 / 附掛起來。
    fcntl.ioctl(tun_fd, TUNSETIFF, ifr)

    return tun_fd


if __name__ == "__main__":
    # 自我測試:建立 tun0 後印出 fd(需 sudo)。
    fd = create_tun("tun0")
    print(f"[tun] created tun0, fd={fd}")
