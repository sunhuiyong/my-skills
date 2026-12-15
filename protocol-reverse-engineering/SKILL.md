---
name: protocol-reverse-engineering
description: Capture authorized local TCP traffic and analyze PCAP or PCAPNG files for handshakes, resets, retransmissions, and known plaintext markers.
---

# Passive TCP Diagnostics

Local adaptation of the MIT-licensed [upstream skill](https://github.com/wshobson/agents/tree/main/plugins/reverse-engineering/skills/protocol-reverse-engineering).

- Prefer an existing capture. For new captures use tcpdump on the routed interface, scoped to the user's local app or test endpoints. Have the user authorize macOS capture in their terminal. Verify that the saved file contains packets.
- Use tcpdump for quick packet inspection and TShark or TCP Viewer CLI for stream analysis. Check the installed CLI help for supported options.
- Group packets by connection. Match SYN, SYN/ACK and ACK; distinguish connections already open at capture start from incomplete handshakes. Check TCP sequence overlap and retransmission flags, and distinguish RST from FIN. Cite frame numbers or stream IDs.
- For a known marker such as loginreq, check individual packets and then the reassembled stream by direction. Report match positions without displaying payloads or credentials. Account for incomplete captures and encryption.
