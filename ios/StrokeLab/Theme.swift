import SwiftUI

/// Bright colors belong to the table: balls, the player's mark and the reference. Around it there is paper, ink,
/// one green for controls and one warning color.
enum Theme {
    static let paper = adaptive(light: 0xF5F3EC, dark: 0x10191C)
    static let ink = adaptive(light: 0x14262B, dark: 0xEEF2EF)
    static let mutedInk = adaptive(light: 0x4A5D5F, dark: 0xA9B8B8)
    static let onAction = adaptive(light: 0xFFFFFF, dark: 0x08231D)
    static let alert = adaptive(light: 0x9A3412, dark: 0xFFB27D)

    static let frame = adaptive(light: 0x1A2B30, dark: 0x2B3D43)
    static let cushion = Color(hex: 0x2F7C7C)
    static let cloth = Color(hex: 0x12525C)
    static let pocket = Color(hex: 0x061214)
    static let chalk = Color(hex: 0xF4F7F2)

    static let player = Color(hex: 0xDDF27A)
    static let reference = Color(hex: 0xFFB27D)
    static let onMark = Color(hex: 0x14262B)

    /// Set used on televised tables: pink 4, purple 5, brown 7.
    static func ball(_ number: Int) -> Color {
        switch number {
        case 1, 9: Color(hex: 0xF8C021)
        case 2: Color(hex: 0x4A86F7)
        case 3: Color(hex: 0xE5483F)
        case 4: Color(hex: 0xF28BB2)
        case 5: Color(hex: 0xA97BF5)
        case 6: Color(hex: 0x4FCB7D)
        case 7: Color(hex: 0xB5602C)
        default: Color(hex: 0x0B0F10)
        }
    }

    private static func adaptive(light: UInt32, dark: UInt32) -> Color {
        Color(UIColor { UIColor(Color(hex: $0.userInterfaceStyle == .dark ? dark : light)) })
    }
}

private extension Color {
    init(hex: UInt32) {
        self.init(red: Double(hex >> 16 & 0xFF) / 255, green: Double(hex >> 8 & 0xFF) / 255, blue: Double(hex & 0xFF) / 255)
    }
}
