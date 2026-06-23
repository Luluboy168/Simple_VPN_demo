"""
vpn.py — 主程式:建立 tun0、開 UDP socket、用 select 同時監看兩邊做加密轉送。
同一份程式兩端都跑,只是參數不同(對等 peer)。
加密 toggle:加上 --plaintext 即不加密直送(供 Wireshark 對照明文 vs 密文)。
"""
import os
import sys
import argparse
import select
import socket

from tun import create_tun
from crypto import TunnelCrypto, derive_key

BUF_SIZE = 65535  # 讀取緩衝;一次讀一個封包,需 >= MTU


def parse_args():
    p = argparse.ArgumentParser(description="Simple AES-GCM TUN-over-UDP VPN")
    p.add_argument("--tun-ip", required=True, help="本端 tun0 overlay IP/前綴,例 10.9.0.1/24")
    p.add_argument("--peer", required=True, help="對端 underlay IP,例 192.168.38.30")
    p.add_argument("--port", type=int, default=9999, help="VPN UDP 埠,預設 9999")
    p.add_argument("--secret", required=True, help="預共享密語")
    p.add_argument("--dev", default="tun0", help="tun 介面名稱,預設 tun0")
    p.add_argument("--mtu", type=int, default=1400, help="tun MTU,預設 1400")
    p.add_argument("--plaintext", action="store_true",
                   help="不加密直送")
    return p.parse_args()


def setup_tun(dev: str, tun_ip: str, mtu: int) -> int:
    """建立 tun 介面並設定 IP / MTU / up(用 ip 指令)。需 root。"""
    fd = create_tun(dev)
    assert os.system(f"ip addr add {tun_ip} dev {dev}") == 0, "ip addr add 失敗"
    assert os.system(f"ip link set dev {dev} mtu {mtu}") == 0, "設定 mtu 失敗"
    assert os.system(f"ip link set dev {dev} up") == 0, "啟用介面失敗"
    return fd


def main():
    args = parse_args()

    tun_fd = setup_tun(args.dev, args.tun_ip, args.mtu)
    print(f"[vpn] tun {args.dev} up, overlay ip = {args.tun_ip}", flush=True)

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("0.0.0.0", args.port))
    peer_addr = (args.peer, args.port)
    print(f"[vpn] udp bound :{args.port}, peer = {peer_addr}, "
          f"encryption = {'OFF (plaintext!)' if args.plaintext else 'AES-256-GCM ON'}", flush=True)

    crypto = TunnelCrypto(derive_key(args.secret)) if not args.plaintext else None

    while True:
        readable, _, _ = select.select([tun_fd, sock], [], [])
        for fd in readable:
            if fd is tun_fd:
                # 方向 A:本機 App -> tun0 讀原始 IP 封包 -> 加密 -> UDP 送對端
                packet = os.read(tun_fd, BUF_SIZE)
                if not packet:
                    continue
                payload = packet if args.plaintext else crypto.encrypt(packet)
                sock.sendto(payload, peer_addr)
            else:
                # 方向 B:UDP 收到對端封包 -> 解密 -> 寫回本機 tun0
                data, _src = sock.recvfrom(BUF_SIZE)
                if args.plaintext:
                    packet = data
                else:
                    packet = crypto.decrypt(data)
                    if packet is None:    # tag 驗證失敗,丟棄
                        continue
                os.write(tun_fd, packet)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[vpn] stopped.")
        sys.exit(0)
