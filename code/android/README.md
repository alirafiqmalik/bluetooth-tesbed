# Android Bluetooth multipoint capture harness

This harness records data during one reproduction of a Bluetooth multipoint failure.
It uses the Android phone as one source device.

The Android capture contains only the phone side of the connection.
Use `--laptop-btmon` to record the Linux laptop side at the same time.
This harness does not record over-the-air radio traffic.

The capture bundle contains these files:

- `bluetooth.btsnoop`: HCI packets for Wireshark.
- `logcat.txt`: Android framework and vendor logs.
- `before/` and `after/`: Bluetooth, audio, and media state.
- `EVENT.txt`: The approximate failure time on the host and phone.
- `bugreport.zip`: The source Android bugreport.
- `metadata.json`: Device, build, timing, and extraction information.

WARNING: A bugreport can contain Bluetooth addresses, device names, account data,
and packet payloads. Remove private data before you share a capture bundle.

## Requirements

Install Android Platform Tools. Make sure that `adb` is in `PATH`.
Install Wireshark or `tshark` to inspect the result.

The Python scripts use only the Python standard library.

## Prepare the phone once

1. Enable **Developer options** and **USB debugging** on the Android phone.
2. Connect the phone by USB.
3. Accept the USB debugging prompt on the phone.
4. Show the device status:

   ```bash
   python3 code/bt_harness.py doctor
   ```

5. If the status reports disabled HCI logging, enable it:

   ```bash
   python3 code/bt_harness.py enable-snoop
   ```

6. Turn Bluetooth off and on.
7. If the next status still reports disabled logging, restart the phone.

The `enable-snoop` command changes two Android settings.
It does not turn Bluetooth off or restart the phone.

## Record the failure

1. Connect the headphones to the laptop and the Android phone.
2. Start media on the phone.
3. Start the capture:

   ```bash
   python3 code/bt_harness.py capture --label multipoint-pause
   ```

4. Pause the media on the phone or tablet.
5. Wait until the disconnect and reconnect loop starts.
6. Immediately press Enter in the capture terminal.
7. Keep the phone connected while Android creates the bugreport.

The command prints the path of the new capture directory.
Each run uses a new timestamped directory under `logs/captures/`.

On a Linux laptop, add its controller to the capture:

```bash
python3 code/bt_harness.py capture --laptop-btmon --label multipoint-pause
```

The `btmon` process requires access to the Bluetooth monitor socket.
Run the harness with suitable local permissions if `btmon` reports `Operation not permitted`.
The bundle then contains `laptop.btsnoop` and `btmon.log`.

For an unattended run, set a duration:

```bash
python3 code/bt_harness.py capture --duration 120 --label multipoint-pause
```

## Inspect the result

Open `bluetooth.btsnoop` in Wireshark. Start near the time in `EVENT.txt`.

These Wireshark display filters are useful:

```text
bthci_evt.code == 0x05
btavrcp
btavdtp
bthci_evt.code == 0x03 || bthci_evt.code == 0x05
bthci_evt.code == 0x03 || bthci_evt.code == 0x05 || btavrcp || btavdtp
```

The first filter shows HCI disconnection events and their reason codes.
Event code `0x03` shows completed classic Bluetooth connections.
The other filters show media control and audio stream signaling.

If `tshark` exists, create a small packet timeline:

```bash
python3 code/bt_harness.py analyze logs/captures/<session>/bluetooth.btsnoop \
  --output logs/captures/<session>/packet_timeline.txt
```

Compare these packets with `logcat.txt`, `before/`, and `after/`.
Look for repeated profile transitions in A2DP, AVRCP, HFP, or LE Audio.

## Record a Samsung phone and tablet together

1. Enable **Developer options** on both Samsung devices.
2. Enable **USB debugging** on both devices.
3. Set **Bluetooth HCI snoop log** to **Enabled** on both devices.
4. Connect both devices to the computer by USB.
5. Accept the USB debugging prompt on each device.
6. List the device serial numbers:

   ```bash
   adb devices -l
   ```

7. Show the status of each device:

   ```bash
   python3 code/bt_harness.py --serial PHONE_SERIAL doctor
   python3 code/bt_harness.py --serial TABLET_SERIAL doctor
   ```

8. Connect the headphones to the phone and tablet.
9. Start the synchronized capture:

   ```bash
   python3 code/bt_harness.py multi-capture \
     --devices PHONE_SERIAL TABLET_SERIAL \
     --label samsung-multipoint-pause
   ```

10. Reproduce the failure.
11. Press Enter immediately after the reconnect loop starts.

The harness records logcat from both devices at the same time.
Then it collects both bugreports in parallel.

For an unattended ten-minute capture, use this command:

```bash
python3 code/bt_harness.py multi-capture \
  --devices PHONE_SERIAL TABLET_SERIAL \
  --duration 600 \
  --label samsung-multipoint-auto
```

Keep both USB cables connected until both bugreports are complete.
Each device gets its own `bluetooth.btsnoop`, `logcat.txt`, and state snapshots.

## Extract an old bugreport

If a bugreport already exists, use this command:

```bash
python3 code/bt_harness.py extract logs/phone_bugreport.zip \
  --output logs/bluetooth.btsnoop
```

The extractor prefers a full raw HCI log.
If no raw log exists, it converts the smaller btsnooz summary.

## Run the tests

```bash
python3 -m unittest discover -s code/tests -v
```
