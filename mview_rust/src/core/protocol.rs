//! MView Communication Protocol
//! Implements binary frame encoding for SSD1306/SH1106 (1024-byte raw & PackBits RLE)
//! and bidirectional ASCII command parsing.

pub const HEADER_MAGIC: [u8; 2] = [0xAA, 0x55];
pub const FRAME_TYPE_OLED: u8 = 0x01;
pub const FRAME_TYPE_RLE: u8 = 0x02;
pub const PAYLOAD_SIZE: usize = 1024;
pub const FOOTER_MAGIC: [u8; 2] = [0x55, 0xAA];

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Esp32Event {
    Ping,
    Battery(u8),
    Command(String),
    Response(String),
    Unknown(String),
}

/// Ultra-fast PackBits byte-level RLE compression (< 0.1ms).
/// Control byte encoding:
/// - 0..=127: (n + 1) literal bytes follow
/// - 129..=255: repeat next byte (257 - n) times
pub fn compress_packbits(data: &[u8]) -> Vec<u8> {
    let n = data.len();
    let mut i = 0;
    let mut out = Vec::with_capacity(n / 2);

    while i < n {
        let b = data[i];
        let mut run = 1;
        let max_run = 128.min(n - i);
        while run < max_run && data[i + run] == b {
            run += 1;
        }

        if run >= 3 || (run >= 2 && b == 0) {
            out.push((257 - run) as u8);
            out.push(b);
            i += run;
        } else {
            let lit_start = i;
            let mut lit_len = 0usize;
            while i < n && lit_len < 128 {
                let rem = n - i;
                if rem >= 3 && data[i] == data[i + 1] && data[i] == data[i + 2] {
                    break;
                }
                if rem >= 2 && data[i] == 0 && data[i + 1] == 0 {
                    break;
                }
                lit_len += 1;
                i += 1;
            }
            out.push((lit_len - 1) as u8);
            out.extend_from_slice(&data[lit_start..lit_start + lit_len]);
        }
    }

    out
}

/// Encapsulates 1024-byte SSD1306/SH1106 page buffer into MView packet.
pub fn build_frame_packet(page_buffer: &[u8; PAYLOAD_SIZE], compress: bool) -> (Vec<u8>, usize) {
    let compressed;
    let (payload, frame_type): (&[u8], u8) = if compress {
        compressed = compress_packbits(page_buffer);
        if compressed.len() < PAYLOAD_SIZE - 16 {
            (&compressed, FRAME_TYPE_RLE)
        } else {
            (page_buffer, FRAME_TYPE_OLED)
        }
    } else {
        (page_buffer, FRAME_TYPE_OLED)
    };

    let p_len = payload.len();
    let checksum = payload.iter().fold(0u8, |acc, &b| acc ^ b);

    let mut packet = Vec::with_capacity(5 + p_len + 3);
    packet.extend_from_slice(&HEADER_MAGIC);
    packet.push(frame_type);
    packet.push(((p_len >> 8) & 0xFF) as u8);
    packet.push((p_len & 0xFF) as u8);
    packet.extend_from_slice(payload);
    packet.push(checksum);
    packet.extend_from_slice(&FOOTER_MAGIC);

    (packet, p_len)
}

/// Parses incoming ASCII lines from ESP32.
pub fn parse_esp32_message(raw_line: &str) -> Option<Esp32Event> {
    let line = raw_line.trim();
    if line.is_empty() {
        return None;
    }

    if line == "PING" {
        return Some(Esp32Event::Ping);
    }

    if let Some(val) = line.strip_prefix("BAT:") {
        if let Ok(pct) = val.trim().parse::<u8>() {
            return Some(Esp32Event::Battery(pct.min(100)));
        }
    }

    if let Some(cmd) = line.strip_prefix("CMD:") {
        return Some(Esp32Event::Command(cmd.trim().to_string()));
    }

    if line.starts_with("RES:") {
        return Some(Esp32Event::Response(line.to_string()));
    }

    Some(Esp32Event::Unknown(line.to_string()))
}

/// Builds ASCII response packet to send back to ESP32.
pub fn build_response(command_type: &str, arg: Option<&str>) -> Vec<u8> {
    let res = match (command_type, arg) {
        ("PING", _) => "PONG\n".to_string(),
        ("BATTERY", Some(a)) => format!("RES:OK:BAT:{}\n", a),
        ("TEMPLATE", Some(a)) => format!("RES:OK:TEMPLATE:{}\n", a),
        ("CONTRAST", Some(a)) => format!("CMD:CONTRAST:{}\n", a),
        _ => format!("RES:OK:{}\n", command_type),
    };
    res.into_bytes()
}
