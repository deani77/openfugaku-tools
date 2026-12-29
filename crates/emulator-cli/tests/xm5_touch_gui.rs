//! Fork-only full native GUI path test. Stock guest and loopback WebRTC only.
use fujimod_catalog_resolution::ResolvedConfiguration;
use fujimod_emulator_boot::xp5::{Run, RunHost};
use fujimod_emulator_cpu::ExecutionPolicy;
use fujimod_emulator_gui::Room;
use std::{env, fs, path::PathBuf, time::{Duration, Instant}};

const SECOND: u64 = 1_000_000_000;

fn word(host: &RunHost, address: u64) -> u32 {
    let mut b = [0; 4];
    host.session().board.inspect_physical(address, &mut b).expect("guest RAM");
    u32::from_le_bytes(b)
}
fn contact(host: &RunHost) -> (u8, u16, u16) {
    let mut b = [0; 6];
    host.session().board.inspect_physical(0x227daec, &mut b).expect("contact RAM");
    (b[0], u16::from_le_bytes([b[2], b[3]]), u16::from_le_bytes([b[4], b[5]]))
}
#[test]
#[ignore = "stock firmware and independent browser driver required"]
fn stock_xm5_touch_via_real_gui_room() {
    let firmware = PathBuf::from(
        env::var_os("FUJIMOD_XM5_TEST_UPDATE").expect("explicit stock X-M5 update path"),
    );
    let output =
        PathBuf::from(env::var_os("FUJIMOD_XM5_TEST_OUTPUT").expect("explicit test output path"));
    fs::create_dir(&output).expect("new test output directory");
    let manifest = output.join("touch-only-manifest.toml");
    let stock = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../catalog/firmware/xm5/1.30/xp5-boot/manifest.toml");
    let mut text = fs::read_to_string(stock).expect("stock manifest");
    text.push_str(
        "\n[[window_options]]\nbase = 0xff926000\n[window_options.set]\n\
         targets = [{address=0x20, part={kind=\"xm5-touch-panel\", interrupt=102}}]\n",
    );
    fs::write(&manifest, text).expect("test-only manifest");
    let config = ResolvedConfiguration::with_overlays(
        "xm5-130",
        &[
            "xm5-130-setup-start".to_owned(),
            "xm5-130-unicorn-execution".to_owned(),
        ],
    )
    .expect("stock configuration");
    fs::create_dir(output.join("run")).expect("new run directory");
    let mut run = Run::new(
        config,
        firmware,
        ExecutionPolicy::Interactive,
        output.join("run"),
    );
    run.manifest = Some(manifest);
    run.camera_settings = [
        ("language".into(), "en".into()),
        ("setup".into(), "done".into()),
    ]
    .into();
    run.settings = Some("mode_dial=P@3000".into());
    run.seconds = Some(Duration::from_secs(60));
    run.wall_seconds = Some(Duration::from_secs(900));
    let mut host = RunHost::open(run).expect("open stock guest");

    let start = host.now();
    while host.now() < start + 8 * SECOND {
        assert!(host.step().expect("preboot step"));
    }
    assert_eq!(word(&host, 0x227dab0), 0);
    assert_eq!(word(&host, 0x227da9c), 0);
    let desc = host.session().control_state().expect("controls").inputs;
    let touch = desc.iter().find(|x| x.id == "touchscreen").expect("touch control");
    assert_eq!((touch.kind.as_str(), touch.supported, touch.width, touch.height),
        ("touch", true, Some(720), Some(480)));
    let room = Room::loopback().expect("loopback room");
    fs::write(output.join("endpoint"), &room.endpoint().url).expect("endpoint");
    let joined = Instant::now();
    let mut viewer = room.join(&mut || joined.elapsed() > Duration::from_secs(180))
        .expect("real browser joined");
    let expected = [(0x80, 125, 350), (0x80, 240, 200), (0, 240, 200)];
    let deadline = Instant::now() + Duration::from_secs(600);
    let mut verified = 0;
    let mut release_tick = None;
    loop {
        assert!(Instant::now() < deadline, "timed out; verified {verified}");
        viewer.service(&mut host).expect("real RPC service");
        assert!(host.step().expect("guest slice"), "guest stopped");
        let frames = host.live_frames();
        viewer.show(&frames).expect("real LCD video");
        viewer.finish_step(&host);
        let reads = word(&host, 0x227dab0);
        let errors = word(&host, 0x227da9c);
        assert_eq!(errors, 0, "guest read errors");
        assert!(reads <= 3, "unexpected extra touch report");
        if verified < 3 {
            assert!(reads <= verified as u32 + 1, "report skipped");
            if reads == verified as u32 + 1 && contact(&host) == expected[verified] {
                verified += 1;
                println!("browser event {verified}: reads={reads}, errors={errors}, contact={:?}", contact(&host));
                fs::write(output.join(format!("verified-{verified}")), "ok").expect("evidence");
                if verified == 3 { release_tick = Some(host.now()); }
            }
        }
        if release_tick.is_some_and(|tick| host.now() >= tick + SECOND / 2) {
            assert_eq!(reads, 3);
            assert_eq!(contact(&host), expected[2]);
            fs::write(output.join("complete"), "3 reports, zero errors, release stable").expect("complete");
            break;
        }
    }
}
