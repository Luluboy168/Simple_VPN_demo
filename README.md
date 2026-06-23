# VPN原理介紹與實作 (codes)

網際網路技術與應用 Term Project  
組員: 111550056 陳晉祿 / 111550150 俞祺譯

## 0. 環境

| 項目 | vmIT (ubuNet01) | vmIT2 (ubuNet02) |
|---|---|---|
| 底層 underlay(enp0s8) | 192.168.38.39 | 192.168.38.30 |
| 通道 overlay(tun0) | 10.9.0.1 | 10.9.0.2 |
| 程式位置 | `~/myvpn/`(tun.py, crypto.py, vpn.py) | 同左 |

- 預共享密語:`ntust-vpn-2026`(兩端必須相同)｜ UDP 埠:`9999`


---

## 1. 啟動 VPN

**vmIT 終端 1:**
```bash
sudo python3 ~/myvpn/vpn.py --tun-ip 10.9.0.1/24 --peer 192.168.38.30 --secret ntust-vpn-2026
```
**vmIT2 終端 1:**
```bash
sudo python3 ~/myvpn/vpn.py --tun-ip 10.9.0.2/24 --peer 192.168.38.39 --secret ntust-vpn-2026
```
看到 `encryption = AES-256-GCM ON` 即成功。

## 2. 驗證通道(vmIT 終端 2)
```bash
ip addr show tun0           # 看到 tun0 帶 10.9.0.1
ping -c4 10.9.0.2           # 透過加密通道 ping 對方
```

## 3. 起 demo 服務(vmIT2 終端 2)
```bash
python3 -m http.server 8080 --bind 10.9.0.2
```
從 vmIT 送「帶密碼」的請求:
```bash
curl "http://10.9.0.2:8080/login?user=admin&pwd=Secret123"
```

## 4. 抓包對照(vmIT2 終端 3)

### (A) 加密模式 → 看到亂碼
```bash
sudo tcpdump -i enp0s8 -n -A udp port 9999
```
此時在 vmIT 重送 `curl ...`,tcpdump 畫面只會出現 **AES 亂碼**,搜不到 `admin` / `Secret123`。

### (B) 明文模式 → 帳密裸奔(對照)
兩端 `Ctrl+C` 停掉 vpn.py,改加 `--plaintext` 重啟:
```bash
# vmIT
sudo python3 ~/myvpn/vpn.py --tun-ip 10.9.0.1/24 --peer 192.168.38.30 --secret ntust-vpn-2026 --plaintext
# vmIT2
sudo python3 ~/myvpn/vpn.py --tun-ip 10.9.0.2/24 --peer 192.168.38.39 --secret ntust-vpn-2026 --plaintext
```
**重啟 vpn 後 tun0 會重建,要「重開」http.server**(否則綁在 10.9.0.2 的服務會失效、curl 連不上):
```bash
# vmIT2 重開服務
python3 -m http.server 8080 --bind 10.9.0.2
```
再抓一次(vmIT2):`sudo tcpdump -i enp0s8 -n -A udp port 9999`,vmIT 重送 curl →
tcpdump 直接出現:
```
GET /login?user=admin&pwd=Secret123 HTTP/1.1
User-Agent: curl/8.14.1
```

## 6. 停止 / 清理
```bash
sudo pkill -f '[v]pn.py'      # 停 vpn(tun0 會自動消失)
pkill -f '[h]ttp.server'      # 停 http 服務
```

## 7. 實測結果
| 項目 | 結果 |
|---|---|
| 兩端 underlay 互通(192.168.38.39 ↔ .30) | ✅ ~0.5 ms |
| 通道建立(tun0 10.9.0.1 ↔ 10.9.0.2) | ✅ |
| 透過通道 ping | ✅ 0% loss, ~1.3 ms |
| HTTP / curl over tunnel | ✅ 200 |
| 底層抓包(加密):搜 admin/Secret123 | ✅ **0 命中**(全亂碼) |
| 底層抓包(明文):搜 admin/Secret123 | ⚠️ **5 命中**(明文 GET 行可見) |
