# Troubleshooting

## It says the driver could not be loaded

Interlimiter uses WinDivert as its network driver. Usually one of two reasons:

- **No administrator rights.** Run the program as administrator.
- **Antivirus blocked it.** Programs that bundle WinDivert are often flagged; you may
  need to allow it in your antivirus settings.

## I set a limit but the speed did not drop

- A download limit is **indirect**: data is slowed after it arrives, with 5–10% drift.
- Browsers use QUIC, where the braking is coarser.
- Above roughly **121 Mbit/s** the packets cannot be kept up with.
- Check that the **Limits on** switch is not turned off.

## I blocked it but the program still connects

- `ping` cannot be blocked: ICMP is sent by the Windows kernel.
- A firewall rule cannot be written for system processes without a file path.
- The **Blocks on** switch may be off.

## I removed the rule but the internet is still off

There may be another firewall rule added by hand. Interlimiter only manages the rules it
wrote itself (those starting with `Interlimiter -`) and never touches others.

## Support

Help → **Open the log folder for support** takes you to the log file. It contains no
personal information. Use Help → Contact support to write to us.
