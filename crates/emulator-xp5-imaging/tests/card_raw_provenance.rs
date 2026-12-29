//! Characterization probe for XP5 card-RAW colour-path selection.
//!
//! Uses a synthetic constant-green first-set table, not real film data.
//! An unrelated still record mimics Sensor::still_raw_at's last-record
//! fallback. It is intentionally not a proposed fix or a hardware claim.
use fujimod_emulator_devices::{Cx, test_host::recording::RecordingHost};
use fujimod_emulator_imaging::xtrans;
use fujimod_emulator_sensor_input::sensor::StillRaw;
use fujimod_emulator_xp5_imaging::imaging::{colour::CardRawCalibration, still::rifp_run_with_lut};
use std::collections::BTreeMap;

const RAM: u64 = 0x1000_0000;
const OUT: usize = 0x1000;
const LUT: usize = 0x2000;

fn pack_matrix(words: &mut BTreeMap<u64, u32>, at: u64, matrix: [[i32; 3]; 3]) {
    for (row, values) in matrix.iter().enumerate() {
        for (column, value) in values.iter().enumerate() {
            let index = 4 * row + column;
            let offset = at + (index as u64 / 2) * 4;
            let shift = (index % 2) * 16;
            *words.entry(offset).or_default() |= ((*value as u32) & 0x1fff) << shift;
        }
    }
}

fn fixture(selector: bool) -> (Vec<u8>, BTreeMap<u64, u32>) {
    let mut ram = vec![0u8; 0x10000];
    // A flat 24x12 RAW with pitch 64 bytes, every CFA site equal.
    for row in 0..12 {
        for col in 0..24 {
            let at = row * 64 + 2 * col;
            ram[at..at + 2].copy_from_slice(&4096u16.to_le_bytes());
        }
    }
    // 17^3 nodes in eight banks as in the existing first-set table tests.
    // R=0, G=4095, B=0 at every valid node.
    for b in 0..17usize {
        for g in 0..17usize {
            for r in 0..17usize {
                let bank = ((b & 1) << 2) | ((g & 1) << 1) | (r & 1);
                let index = (b >> 1) * 81 + (g >> 1) * 9 + (r >> 1);
                let at = LUT + (bank * 729 + index) * 8;
                ram[at..at + 4].copy_from_slice(&(4095u32 << 16).to_le_bytes());
            }
        }
    }
    let mut words = BTreeMap::from([
        (0x08, 0x1122_0000u32),
        (0x0c, RAM as u32),
        (0x1c, 64),
        (0x20, 12 << 16 | 24),
        (0x40, (RAM + OUT as u64) as u32),
        (0x50, 48),
        (0x6000, u32::from(selector)),
        (0x6034, (RAM + LUT as u64) as u32),
        (0x6038, 0),
        (0x603c, 1),
    ]);
    pack_matrix(
        &mut words,
        0x6004,
        [[1024, 0, 1436], [1024, -352, -731], [1024, 1815, 0]],
    );
    pack_matrix(
        &mut words,
        0x601c,
        [[306, 601, 117], [-173, -339, 512], [512, -429, -83]],
    );
    (ram, words)
}

fn develop(raw: Option<StillRaw>, selector: bool) -> [u8; 4] {
    let (ram, words) = fixture(selector);
    let mut host = RecordingHost {
        ram_base: RAM,
        ram,
        ..Default::default()
    };
    let picture = rifp_run_with_lut(
        &mut Cx::new(&mut host, 0, 0, 0),
        |o| words.get(&o).copied().unwrap_or(0),
        raw,
        xtrans::Cfa::XTrans,
        None,
        CardRawCalibration::default(),
    )
    .unwrap();
    assert_eq!((picture.width, picture.lines), (24, 12));
    host.ram[OUT..OUT + 4].try_into().unwrap()
}

#[test]
fn last_record_fallback_changes_card_raw_colour_selector() {
    // This record does not cover any byte of the input. Its exposure is the
    // same as neutral calibration, so exposure does not explain the switch.
    let unrelated = StillRaw {
        address: RAM + 0x20_000,
        pitch: 64,
        width: 24,
        lines: 12,
        packed12: false,
        exposure: 1.0,
        ..Default::default()
    };
    let card = develop(None, true);
    let fallback = develop(Some(unrelated), true);
    let disabled = develop(Some(unrelated), false);
    let control = develop(None, false);
    println!("card={card:?} fallback={fallback:?} disabled={disabled:?} control={control:?}");
    assert_eq!(card, [150, 150, 44, 21], "selector applied");
    assert_ne!(control, card, "selector-off card path is distinguishable");
    assert_ne!(
        fallback, card,
        "last-record fallback suppresses selected table"
    );
    assert_eq!(fallback, disabled, "fallback ignores selector enable");
}
