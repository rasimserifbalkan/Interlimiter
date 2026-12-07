# Limits and blocking

## Speed limit

The rule window has separate limits for download and upload. You can pick the unit:
KB/s, MB/s or Mbit/s. Internet plans are usually described in Mbit/s.

**How the limit works:** packets are **delayed**, not dropped. Dropping packets makes
TCP back off, which pushes the speed below the target.

**Limits you should know about:**

- The real speed fluctuates around the target by **5–10%**.
- A download limit is **indirect**: the data has already arrived when it is slowed.
- For programs using QUIC (browsers) the braking is coarser.
- Above roughly **121 Mbit/s** the packets cannot be kept up with.

## Blocking

**Block internet** writes a Windows Firewall rule. The rule stays in Windows: it applies
when the program is closed and after a restart.

You get a warning before blocking a program in the Windows system folder. Blocking
`svchost.exe`, for example, stops DNS and cuts **all** internet on the computer.

## What cannot be blocked

- System processes whose file path cannot be read.
- `ping` (ICMP is sent by the Windows kernel, not through the program).
