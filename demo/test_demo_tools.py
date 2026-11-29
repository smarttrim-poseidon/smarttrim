    assert result.returncode == 0, (
        f"Browser exited with code {result.returncode}\n"
        f"stderr: {result.stderr}"
    )
    assert result.stdout.strip(), (
        f"Browser returned an empty page\nstderr: {result.stderr}"
    )
    return result.stdout


@needs_media
@pytest.mark.parametrize("clip_id", list(EXPECTED))
def test_displayed_statistics_match_the_detection_csvs(tmp_path, clip_id):
    import re
    html = _rendered_page(tmp_path, f"?clip={clip_id}")
    clips = {c["id"]: c for c in _manifest()["clips"]}

    # Comparison chart: one row per recording (plus a valid-frames row where a segment is invalid).
    bars = {(m["clip"], m["kind"]): (int(m["det"]), int(m["frames"]), float(m["rate"])) for m in re.finditer(
        r'data-clip="(?P<clip>[^"]+)" data-kind="(?P<kind>\w+)"\s+data-detected="(?P<det>\d+)" '
        r'data-frames="(?P<frames>\d+)" data-rate="(?P<rate>[\d.]+)"', html)}
    expected_bars = {}
    for cid, clip in clips.items():
        ref = reference_stats(clip)
        expected_bars[(cid, "all")] = (ref["detected"], ref["analysed"], ref["rate"])
        if ref["has_invalid"]:
            expected_bars[(cid, "valid")] = (ref["valid_detected"], ref["valid_frames"], ref["valid_rate"])
    # On failure, show any loader error the page recorded for a recording ("unavailable" rows).
    assert bars == expected_bars, re.findall(r'data-clip="([^"]+)" title="([^"]*)"><span class="bar-name">', html)

    # Selected-recording panel: headline rate(s) and tiles.
    shown = dict(re.findall(r'data-stat="([\w-]+)">([^<]*)<', html))
    ref = reference_stats(clips[clip_id])
    assert shown["analysed"] == str(ref["analysed"])
    assert shown["detected"] == str(ref["detected"])
    assert shown["not-detected"] == str(ref["not_detected"])
    assert shown["rate"] == f"{ref['rate']:.1f}"
    assert shown["duration"] == f"{ref['duration_s']:.2f} s"
    if ref["has_invalid"]:
        assert shown["valid-frames"] == str(ref["valid_frames"])
        assert shown["valid-detected"] == str(ref["valid_detected"])
        assert shown["valid-rate"] == f"{ref['valid_rate']:.1f}"
        assert "detection rate, all frames" in html and "valid frames only (excl. 769–909)" in html
    else:
        assert "valid-rate" not in shown

    # Recording steps (bench -> water): a clip with an invalid segment shows its valid-frames rate, labelled.
    steps = re.findall(r'data-step="([^"]+)".*?<span class="step-id">([^<]*)</span>\s*'
                       r'<span class="step-rate">([\d.]+)<small>%</small></span>', html, re.S)
    expected_steps = []
    for cid, clip in clips.items():
        r = reference_stats(clip)
        expected_steps.append((cid, cid + (" · valid frames" if r["has_invalid"] else ""),
                               f"{r['valid_rate'] if r['has_invalid'] else r['rate']:.1f}"))
    assert steps == expected_steps
    assert f'id="stats-title">{clips[clip_id]["label"]}<' in html
    assert "they are not direct measures of vessel stability" in html


@needs_media
@pytest.mark.parametrize("clip_id", list(EXPECTED))
def test_showcase_view_statistics_match_the_detection_csvs(tmp_path, clip_id):
    """Showcase View: headline rate and compact chart come from the same CSVs; invalid frames stay excluded and labelled."""
    import re
    html = _rendered_page(tmp_path, f"?view=showcase&clip={clip_id}")
    clips = {c["id"]: c for c in _manifest()["clips"]}
    assert re.search(r'<body[^>]*class="[^"]*\bshowcase\b', html), "showcase view not applied"
    assert 'id="view-showcase" aria-pressed="true"' in html

    ref = reference_stats(clips[clip_id])
    shown = dict(re.findall(r'data-sc="([\w-]+)">([^<]*)<', html))
    if ref["has_invalid"]:
        assert (shown["rate"], shown["detected"], shown["frames"]) == (
            f"{ref['valid_rate']:.1f}", str(ref["valid_detected"]), str(ref["valid_frames"]))
        assert shown["all-rate"] == f"{ref['rate']:.1f}"
        assert "excluded: marker detached" in html
    else:
        assert (shown["rate"], shown["detected"], shown["frames"]) == (
            f"{ref['rate']:.1f}", str(ref["detected"]), str(ref["analysed"]))
        assert "all-rate" not in shown

    bars = re.findall(r'data-sc-clip="([^"]+)"\s+data-sc-rate="([\d.]+)" data-sc-detected="(\d+)" data-sc-frames="(\d+)"', html)
    expected = []
    for cid, clip in clips.items():
        r = reference_stats(clip)
        expected.append((cid, f"{r['valid_rate'] if r['has_invalid'] else r['rate']:.1f}",
                         str(r["valid_detected"] if r["has_invalid"] else r["detected"]),
                         str(r["valid_frames"] if r["has_invalid"] else r["analysed"])))
    assert bars == expected
    assert html.count("they are not direct measures of vessel stability") >= 2      # both views keep the note
    assert "not a hydrodynamic simulation" in html


def test_vendored_three_js_matches_recorded_checksums():
    vendor = DEMO_DIR / "vendor" / "three"
    lines = [line.split() for line in (vendor / "VERSION.txt").read_text().splitlines()
             if len(line.split()) >= 2 and len(line.split()[0]) == 64]
    assert len(lines) == 4
    for digest, name, *_ in lines:
        assert hashlib.sha256((vendor / name).read_bytes()).hexdigest() == digest, name

