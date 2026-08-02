# Linux Bluetooth capture

Use BlueZ `btmon` to record the HCI traffic between Linux and the headphones.

```bash
sudo btmon -w logs/laptop.btsnoop
```

Reproduce the failure. Then press Ctrl+C.

The capture includes host/controller commands, events, and profile data.
It does not include the raw over-the-air baseband traffic.
