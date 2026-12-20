# Windows mocap sender

Run these scripts on the Windows PC running OptiTrack Motive to forward rigid-body
poses to the Linux data collectors. Keep `MocapHopper.py` and `NatNetClient.py` in
the same folder. The original filenames and script behavior are preserved.

## Setup and run

1. Install Python 3 and NumPy on Windows:
   ```powershell
   python -m pip install numpy
   ```
2. In `MocapHopper.py`, set `server_address` to the receiving Linux PC's IP.
   The saved destination is `192.168.10.18`, with UDP port `8000`.
3. In Motive, enable rigid-body streaming. Match the network settings in
   `NatNetClient.py`: server and local addresses default to `127.0.0.1`
   (Motive and this sender on the same PC), multicast address `239.255.42.99`,
   command port `1510`, and data port `1511`. Adjust the addresses if using a
   different network interface.
4. Start the desired Linux data collector, then run from this folder on Windows:
   ```powershell
   python MocapHopper.py
   ```
   Allow the configured UDP traffic through the machines' firewalls as needed.
   Stop the sender with Ctrl+C.

## Receiver compatibility

The active rigid-body callback sends a pickled NumPy array per rigid body:

```text
[rigid_body_id, qx, qy, qz, qw, x, y, z]
```

The high-rate density and penetration-depth collectors under
`highlevel/terrain_manipulation/src/data_collectors/density_project/` listen
directly on UDP port `8000`. They do not require the separate
`traveler_optitrack.py` ROS bridge for their direct mocap recording. Avoid running
the bridge and a direct UDP collector on the same receiving port simultaneously.

`piv_sideview_data_collector.py` records trial/session metadata only and does not
record mocap samples.

Despite the sender's historical `MocapHopper.py` name, its rigid-body callback is
enabled; the unlabeled hopper-marker callback is disabled.
