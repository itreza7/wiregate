# WireGuard Configuration Files

Place your WireGuard `.conf` files in this folder.

## Format

Each config file should follow the standard WireGuard format:

```ini
[Interface]
PrivateKey = <your-private-key>
Address = 10.0.0.2/32
DNS = 1.1.1.1

[Peer]
PublicKey = <server-public-key>
Endpoint = server.example.com:51820
AllowedIPs = 0.0.0.0/0
```

## Notes

- File names appear in the endpoint list (e.g., `US-West.conf` → "US-West")
- The `[Socks5]` and `[http]` sections are managed automatically by WireGate
- Do not commit your config files — they contain private keys
