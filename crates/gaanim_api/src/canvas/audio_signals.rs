//! Signals read from an audio clip's analysis, for audio-reactive animation.
//!
//! Each signal is a native function of the scene time: it finds where the
//! clip is playing (its start, offset, speed and loop) and looks the
//! analysis up there, so a seek or an export reads what playback reads. A
//! clip that has not played yet, or has stopped, reads 0.

use std::sync::{Arc, Mutex};

use gaanim_animation::{ReactiveFunction, ReactiveInput, ScalarSource};
use gaanim_media::AudioTrack;
use gaanim_media::analysis::{
    AnalysisError, AudioAnalysis, ONSET_GAP, Series, TempoEstimate, analyze_file, file_fingerprint,
};

/// What each band of a spectrum is measured against.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub enum SpectrumScale {
    /// Each band against its own loud end: every band moves, even quiet
    /// highs.
    #[default]
    Band,
    /// Every band against the loudest of them: the spectrum keeps its real
    /// shape (bass tall, highs low).
    Global,
}

use super::AudioClip;

mod grid;
pub use grid::AudioGrid;

/// WGSL functions that read an audio clip's analysis from `gaanim_data`, put
/// before the source of a shader built with [`AudioClip::shader_data`].
/// `ago` is in scene seconds before the current frame; `x` runs from 0 (20
/// Hz) to 1 (the top of the analysis, about 11 kHz) on a log scale. All
/// read 0 while the clip does not play.
pub const AUDIO_SHADER_FUNCTIONS: &str = r#"
fn gaanim_audio_frames() -> i32 {
    return i32(gaanim_data[0].x);
}

fn gaanim_audio_bin(frame: i32, bin: i32) -> f32 {
    if (frame < 0 || frame >= gaanim_audio_frames()) {
        return 0.0;
    }
    let b = clamp(bin, 0, 95);
    return gaanim_data[1 + frame * 24 + b / 4][b % 4];
}

fn gaanim_audio_level_at(frame: i32) -> f32 {
    if (frame < 0 || frame >= gaanim_audio_frames()) {
        return 0.0;
    }
    return gaanim_data[1 + gaanim_audio_frames() * 24 + frame / 4][frame % 4];
}

// The analysis frame the clip played `ago` scene seconds ago, or -1.
fn gaanim_audio_position(ago: f32) -> f32 {
    if (gaanim_uniforms.gaanim_audio_time < 0.0) {
        return -1.0;
    }
    let source = gaanim_uniforms.gaanim_audio_time - max(ago, 0.0) * gaanim_data[0].z;
    if (source < 0.0) {
        return -1.0;
    }
    return source * gaanim_data[0].y;
}

// The spectrum at `x` (0 = 20 Hz, 1 = the top, log scale), 0 to 1 against
// each frequency's own loud end, `ago` seconds ago.
fn gaanim_audio_spectrum(x: f32, ago: f32) -> f32 {
    let position = gaanim_audio_position(ago);
    if (position < 0.0) {
        return 0.0;
    }
    let frame = i32(floor(position));
    let along = fract(position);
    let place = clamp(x, 0.0, 1.0) * 96.0 - 0.5;
    let bin = i32(floor(place));
    let across = fract(place);
    let now = mix(gaanim_audio_bin(frame, bin), gaanim_audio_bin(frame, bin + 1), across);
    let next = mix(gaanim_audio_bin(frame + 1, bin), gaanim_audio_bin(frame + 1, bin + 1), across);
    return mix(now, next, along);
}

// The loudness, 0 to 1, `ago` seconds ago.
fn gaanim_audio_level(ago: f32) -> f32 {
    let position = gaanim_audio_position(ago);
    if (position < 0.0) {
        return 0.0;
    }
    let frame = i32(floor(position));
    return mix(gaanim_audio_level_at(frame), gaanim_audio_level_at(frame + 1), fract(position));
}

// Where `hz` falls on the `x` scale of gaanim_audio_spectrum.
fn gaanim_audio_x(hz: f32) -> f32 {
    return log(max(hz, 20.0) / 20.0) / log(gaanim_data[0].w / 20.0);
}

// The mean spectrum between `low` and `high` Hz, `ago` seconds ago.
fn gaanim_audio_band(low: f32, high: f32, ago: f32) -> f32 {
    let lowest = gaanim_audio_x(low);
    let highest = gaanim_audio_x(max(high, low));
    var total = 0.0;
    for (var i = 0; i < 8; i += 1) {
        total += gaanim_audio_spectrum(mix(lowest, highest, (f32(i) + 0.5) / 8.0), ago);
    }
    return total / 8.0;
}
"#;

/// The uniform holding the clip's source second, read by
/// [`AUDIO_SHADER_FUNCTIONS`].
pub const AUDIO_TIME_UNIFORM: &str = "gaanim_audio_time";

/// A clip packed for a shader: its data and its time uniform's signal.
pub type AudioShaderData = (Arc<[[f32; 4]]>, ScalarSource);

impl AudioClip {
    /// The clip's analysis packed for [`AUDIO_SHADER_FUNCTIONS`], and the
    /// signal of its [`AUDIO_TIME_UNIFORM`]: the source second where the
    /// clip plays, or -1. `gaanim_data[0]` holds the frame count, the frame
    /// rate, the clip's speed and the top frequency; then 24 `vec4`s per
    /// frame hold its 96 bins, each against its own loud end; then the
    /// loudness, four frames per `vec4`.
    pub fn shader_data(&self) -> Result<AudioShaderData, AnalysisError> {
        use gaanim_media::analysis::BINS;
        let analysis = self.analysis()?;
        let frames = analysis.frames();
        let speed = if self.track.speed > 0.0 {
            self.track.speed
        } else {
            1.0
        };
        let references: Vec<f32> = (0..BINS)
            .map(|bin| {
                analysis.loud_end((0..frames).map(|frame| analysis.spectrum_row(frame)[bin].sqrt()))
            })
            .collect();
        let mut data = Vec::with_capacity(1 + frames * BINS / 4 + frames.div_ceil(4));
        data.push([
            frames as f32,
            analysis.frame_rate as f32,
            speed as f32,
            analysis.nyquist() as f32,
        ]);
        for frame in 0..frames {
            let row = analysis.spectrum_row(frame);
            for chunk in 0..BINS / 4 {
                data.push(std::array::from_fn(|lane| {
                    let bin = chunk * 4 + lane;
                    let reference = references[bin];
                    if reference > 0.0 {
                        (row[bin].sqrt() / reference).clamp(0.0, 1.0)
                    } else {
                        0.0
                    }
                }));
            }
        }
        let level = analysis.level();
        for chunk in level.values.chunks(4) {
            data.push(std::array::from_fn(|lane| {
                chunk.get(lane).copied().unwrap_or(0.0)
            }));
        }
        let duration = analysis.duration;
        let plays = Arc::clone(&self.plays);
        let time = move |time: f64| {
            let plays = plays.lock().expect("audio plays poisoned");
            plays
                .iter()
                .rev()
                .find_map(|track| track.source_time(time, duration))
                .unwrap_or(-1.0)
        };
        Ok((data.into(), self.source(time, "shader-time".to_string())))
    }

    /// The analysis of the clip's file, computed once per file.
    pub fn analysis(&self) -> Result<Arc<AudioAnalysis>, AnalysisError> {
        analyze_file(&self.track.path)
    }

    /// Scene second of the clip's latest play, or `None` before it plays.
    pub fn start_time(&self) -> Option<f64> {
        self.plays
            .lock()
            .expect("audio plays poisoned")
            .last()
            .map(|track| track.start_time)
    }

    /// Scene seconds the clip plays for: its duration, or the rest of the
    /// file from its offset at its speed.
    pub fn length(&self) -> Result<f64, AnalysisError> {
        if let Some(duration) = self.track.duration {
            return Ok(duration);
        }
        let analysis = self.analysis()?;
        let speed = if self.track.speed > 0.0 {
            self.track.speed
        } else {
            1.0
        };
        Ok((analysis.duration - self.track.source_offset).max(0.0) / speed)
    }

    /// Loudness, 0 to 1, smoothed by `smoothing` in `[0, 1)`; with
    /// `range_db`, on a decibel scale from that far below the loud end.
    pub fn level(
        &self,
        smoothing: f64,
        range_db: Option<f64>,
    ) -> Result<ScalarSource, AnalysisError> {
        let analysis = self.analysis()?;
        let series = match range_db {
            Some(range) => analysis.level_in_db(range)?,
            None => analysis.level(),
        }
        .smoothed(smoothing)?;
        let key = match range_db {
            Some(range) => format!("level:{smoothing}:db{range}"),
            None => format!("level:{smoothing}"),
        };
        Ok(self.series_source(series, key))
    }

    /// Amplitude of the frequencies between `low` and `high` Hz, 0 to 1,
    /// smoothed by `smoothing` in `[0, 1)`.
    pub fn band(&self, low: f64, high: f64, smoothing: f64) -> Result<ScalarSource, AnalysisError> {
        let series = self.analysis()?.band(low, high)?.smoothed(smoothing)?;
        Ok(self.series_source(series, format!("band:{low}:{high}:{smoothing}")))
    }

    /// 1 at each onset, decaying to 0 with time constant `decay` seconds;
    /// with `band`, only the onsets between those frequencies (Hz), so a
    /// kick drum does not pulse with the hi-hats.
    pub fn pulse(
        &self,
        decay: f64,
        band: Option<(f64, f64)>,
    ) -> Result<ScalarSource, AnalysisError> {
        self.pulse_with(decay, band, None, ONSET_GAP)
    }

    /// Pulse on the hits selected by [`Self::onsets_with`].
    pub fn pulse_with(
        &self,
        decay: f64,
        band: Option<(f64, f64)>,
        threshold: Option<f64>,
        min_gap: f64,
    ) -> Result<ScalarSource, AnalysisError> {
        if !decay.is_finite() || decay <= 0.0 {
            return Err(AnalysisError::InvalidDecay(decay));
        }
        let analysis = self.analysis()?;
        let onsets = analysis.detect_onsets(band, threshold, min_gap)?;
        let duration = analysis.duration;
        let plays = Arc::clone(&self.plays);
        let decay = decay.max(1e-6);
        let sample = move |time: f64| {
            each_play(&plays, |track| {
                let source = track.source_time(time, duration)?;
                let onset = last_hit(&onsets, source)?;
                // An onset before the clip's offset, or in an earlier loop
                // cycle, does not pulse now.
                if onset < track.source_offset {
                    return None;
                }
                let elapsed = (source - onset).max(0.0) / track.speed.max(1e-9);
                Some((-elapsed / decay).exp())
            })
        };
        Ok(self.source(
            sample,
            format!("pulse:{decay}:{band:?}:{threshold:?}:{min_gap}"),
        ))
    }

    /// `bands` amplitudes over log-spaced frequency bands from `low` to
    /// `high` Hz (the analysis's top frequency when `None`), lowest first,
    /// 0 to 1 against each band's own loud end or, with
    /// [`SpectrumScale::Global`], against the loudest band's.
    pub fn spectrum(
        &self,
        bands: usize,
        low: f64,
        high: Option<f64>,
        smoothing: f64,
        scale: SpectrumScale,
    ) -> Result<Vec<ScalarSource>, AnalysisError> {
        let analysis = self.analysis()?;
        let nyquist = analysis.nyquist();
        let high = high.unwrap_or(nyquist);
        if !(low.is_finite() && low > 0.0 && high > low && high <= nyquist) || bands == 0 {
            return Err(AnalysisError::InvalidBand { low, high, nyquist });
        }
        let ratio = (high / low).powf(1.0 / bands as f64);
        let ranges: Vec<(f64, f64)> = (0..bands)
            .map(|index| {
                let from = low * ratio.powi(index as i32);
                let to = if index + 1 == bands {
                    high
                } else {
                    low * ratio.powi(index as i32 + 1)
                };
                (from, to)
            })
            .collect();
        match scale {
            SpectrumScale::Band => ranges
                .into_iter()
                .map(|(from, to)| self.band(from, to, smoothing))
                .collect(),
            SpectrumScale::Global => {
                let amplitudes = ranges
                    .iter()
                    .map(|&(from, to)| analysis.band_amplitudes(from, to))
                    .collect::<Result<Vec<_>, _>>()?;
                let reference = analysis.loud_end(amplitudes.iter().flatten().copied());
                ranges
                    .iter()
                    .zip(amplitudes)
                    .map(|(&(from, to), values)| {
                        let series = Series {
                            frame_rate: analysis.frame_rate,
                            values: values
                                .into_iter()
                                .map(|value| (value / reference).clamp(0.0, 1.0))
                                .collect(),
                        }
                        .smoothed(smoothing)?;
                        Ok(self.series_source(
                            series,
                            format!("global:{low}:{high}:{bands}:{from}:{to}:{smoothing}"),
                        ))
                    })
                    .collect()
            }
        }
    }

    /// The steady tempo of the clip between `min_bpm` and `max_bpm`, in the
    /// clip's own seconds: its BPM follows the clip's speed and its offset
    /// is the first beat at or after the clip's start.
    pub fn tempo(&self, min_bpm: f64, max_bpm: f64) -> Result<TempoEstimate, AnalysisError> {
        let estimate = self.analysis()?.tempo(min_bpm, max_bpm)?;
        let speed = if self.track.speed > 0.0 {
            self.track.speed
        } else {
            1.0
        };
        let bpm = estimate.bpm * speed;
        let beat = 60.0 / bpm;
        let offset = ((estimate.offset - self.track.source_offset) / speed).rem_euclid(beat);
        Ok(TempoEstimate {
            bpm,
            offset,
            confidence: estimate.confidence,
        })
    }

    /// The loudness (or the band `low`-`high` Hz) over the last `span`
    /// seconds at `points` evenly spaced instants, oldest first: point `i`
    /// reads it `span * (1 - i / (points - 1))` seconds ago, so the values
    /// scroll from the last point to the first as the clip plays.
    pub fn waveform(
        &self,
        points: usize,
        span: f64,
        band: Option<(f64, f64)>,
        smoothing: f64,
    ) -> Result<Vec<ScalarSource>, AnalysisError> {
        let analysis = self.analysis()?;
        let (series, name) = match band {
            Some((low, high)) => (
                analysis.band(low, high)?.smoothed(smoothing)?,
                format!("band:{low}:{high}:{smoothing}"),
            ),
            None => (
                analysis.level().smoothed(smoothing)?,
                format!("level:{smoothing}"),
            ),
        };
        let last = points.saturating_sub(1).max(1) as f64;
        Ok((0..points)
            .map(|index| {
                let ago = if points > 1 {
                    span * (1.0 - index as f64 / last)
                } else {
                    0.0
                };
                self.delayed_series_source(series.clone(), ago, format!("{name}:ago:{ago}"))
            })
            .collect())
    }

    /// The signed waveform, -1 to 1 against the file's peak, at `points`
    /// evenly spaced instants of the last `span` seconds, oldest first, like
    /// [`Self::waveform`] but the sound itself rather than its loudness: an
    /// oscilloscope.
    pub fn samples(&self, points: usize, span: f64) -> Result<Vec<ScalarSource>, AnalysisError> {
        let analysis = self.analysis()?;
        let duration = analysis.duration;
        let last = points.saturating_sub(1).max(1) as f64;
        Ok((0..points)
            .map(|index| {
                let ago = if points > 1 {
                    span * (1.0 - index as f64 / last)
                } else {
                    0.0
                };
                let analysis = Arc::clone(&analysis);
                let plays = Arc::clone(&self.plays);
                let sample = move |time: f64| {
                    // The waveform is signed: the play that sounds, not the
                    // loudest, so a silent play does not hide it.
                    let plays = plays.lock().expect("audio plays poisoned");
                    plays
                        .iter()
                        .rev()
                        .find_map(|track| track.source_time(time - ago, duration))
                        .map_or(0.0, |source| analysis.sample_at(source))
                };
                self.source(sample, format!("samples:ago:{ago}"))
            })
            .collect())
    }

    /// Seconds from the clip's start at which a sound starts (a drum hit, a
    /// note, a syllable), following the clip's offset, speed and length;
    /// with `band`, only the onsets between those frequencies (Hz).
    pub fn onsets(&self, band: Option<(f64, f64)>) -> Result<Vec<f64>, AnalysisError> {
        self.onsets_with(band, None, ONSET_GAP)
    }

    /// Detected hits in clip seconds with a relative threshold and a minimum
    /// spacing in source seconds, as in [`AudioAnalysis::detect_onsets`].
    pub fn onsets_with(
        &self,
        band: Option<(f64, f64)>,
        threshold: Option<f64>,
        min_gap: f64,
    ) -> Result<Vec<f64>, AnalysisError> {
        let analysis = self.analysis()?;
        let onsets = analysis.detect_onsets(band, threshold, min_gap)?;
        let mut track = self.track.clone();
        track.start_time = 0.0;
        Ok(track.scene_times(&onsets, analysis.duration, f64::MAX))
    }

    fn series_source(&self, series: Series, recipe: String) -> ScalarSource {
        self.delayed_series_source(series, 0.0, recipe)
    }

    /// `series` where the clip played `ago` seconds before the scene time.
    fn delayed_series_source(&self, series: Series, ago: f64, recipe: String) -> ScalarSource {
        let duration = series.values.len() as f64 / series.frame_rate;
        let plays = Arc::clone(&self.plays);
        let sample = move |time: f64| {
            each_play(&plays, |track| {
                track
                    .source_time(time - ago, duration)
                    .map(|source| series.at(source))
            })
        };
        self.source(sample, recipe)
    }

    fn source(
        &self,
        sample: impl Fn(f64) -> f64 + Send + Sync + 'static,
        recipe: String,
    ) -> ScalarSource {
        let fingerprint = file_fingerprint(&self.track.path);
        let plays = Arc::clone(&self.plays);
        let function = ReactiveFunction::new(0, 1, vec![ReactiveInput::Time], move |arguments| {
            Ok(vec![sample(arguments[0])])
        })
        // The plays place the analysis on the timeline, so they are part of
        // what the callback computes.
        .with_recipe_fn(move || {
            let plays = plays.lock().ok()?;
            let placed: Vec<String> = plays.iter().map(play_recipe).collect();
            Some(format!("audio:{fingerprint}:{recipe}:[{}]", placed.join(";")).into())
        });
        ScalarSource::function(function).expect("an audio signal is a scalar of time")
    }
}

/// Allow for cancellation when a scene seek subtracts a nonzero play start.
fn last_hit(times: &[f64], time: f64) -> Option<f64> {
    let index = times.partition_point(|&t| t <= time + 1e-9);
    times.get(index.checked_sub(1)?).copied()
}

/// The largest value of `read` over the clip's plays; 0 when none plays.
fn each_play(plays: &Mutex<Vec<AudioTrack>>, read: impl Fn(&AudioTrack) -> Option<f64>) -> f64 {
    plays
        .lock()
        .expect("audio plays poisoned")
        .iter()
        .filter_map(read)
        .fold(0.0, f64::max)
}

fn play_recipe(track: &AudioTrack) -> String {
    format!(
        "{}:{:?}:{}:{:?}:{}:{}",
        track.start_time,
        track.duration,
        track.source_offset,
        track.source_duration,
        track.speed,
        track.looping
    )
}

#[cfg(test)]
mod tests {
    use super::super::{PlayItem, SceneModel};
    use super::SpectrumScale;
    use gaanim_animation::ScalarSource;

    /// A WAV of `seconds` of silence with a loud 80 Hz tone in `[on, off)`.
    fn write_wav(path: &std::path::Path, seconds: f64, on: f64, off: f64) {
        let rate = 22_050u32;
        let samples: Vec<i16> = (0..(seconds * f64::from(rate)) as usize)
            .map(|n| {
                let t = n as f64 / f64::from(rate);
                if (on..off).contains(&t) {
                    ((std::f64::consts::TAU * 80.0 * t).sin() * 20_000.0) as i16
                } else {
                    0
                }
            })
            .collect();
        let data_len = (samples.len() * 2) as u32;
        let mut bytes = Vec::with_capacity(44 + data_len as usize);
        bytes.extend_from_slice(b"RIFF");
        bytes.extend_from_slice(&(36 + data_len).to_le_bytes());
        bytes.extend_from_slice(b"WAVEfmt ");
        bytes.extend_from_slice(&16u32.to_le_bytes());
        bytes.extend_from_slice(&1u16.to_le_bytes()); // PCM
        bytes.extend_from_slice(&1u16.to_le_bytes()); // mono
        bytes.extend_from_slice(&rate.to_le_bytes());
        bytes.extend_from_slice(&(rate * 2).to_le_bytes());
        bytes.extend_from_slice(&2u16.to_le_bytes());
        bytes.extend_from_slice(&16u16.to_le_bytes());
        bytes.extend_from_slice(b"data");
        bytes.extend_from_slice(&data_len.to_le_bytes());
        for sample in samples {
            bytes.extend_from_slice(&sample.to_le_bytes());
        }
        std::fs::write(path, bytes).unwrap();
    }

    fn at(source: &ScalarSource, time: f64) -> f64 {
        source.evaluate(time, |_| None).unwrap()
    }

    #[test]
    fn signals_follow_the_clip_on_the_timeline() {
        let directory =
            std::env::temp_dir().join(format!("gaanim-audio-signals-{}", std::process::id()));
        std::fs::create_dir_all(&directory).unwrap();
        let path = directory.join("hit.wav");
        write_wav(&path, 2.0, 0.5, 1.0);

        let mut scene = SceneModel::new(16.0, 9.0);
        let clip = scene.audio(&path, None, 1.0, 0.0, 0.0).unwrap();
        let bass = clip.band(20.0, 150.0, 0.0).unwrap();
        let treble = clip.band(2000.0, 8000.0, 0.0).unwrap();
        let pulse = clip.pulse(0.1, None).unwrap();
        let level = clip.level(0.0, None).unwrap();
        // Before the clip plays, every signal reads 0.
        assert_eq!(at(&bass, 1.7), 0.0);
        assert_eq!(clip.start_time(), None);

        scene.wait(1.0);
        scene
            .play_items(vec![PlayItem::Audio(clip.clone())])
            .unwrap();
        assert_eq!(clip.start_time(), Some(1.0));
        // The tone sounds from scene second 1.5 to 2.0.
        assert!(at(&bass, 1.75) > 0.9, "{}", at(&bass, 1.75));
        assert!(at(&level, 1.75) > 0.9);
        assert!(at(&bass, 1.2) < 0.01 && at(&bass, 2.4) < 0.01);
        assert!(at(&treble, 1.75) < 0.05);
        assert_eq!(at(&bass, 3.5), 0.0, "silent once the clip has ended");
        // The onset at the tone's start pulses at 1.5 and decays.
        let onsets = clip.onsets(None).unwrap();
        assert!(
            onsets.iter().any(|onset| (onset - 0.5).abs() < 0.04),
            "{onsets:?}"
        );
        assert!(at(&pulse, 1.52) > 0.4, "{}", at(&pulse, 1.52));
        assert!(at(&pulse, 1.9) < at(&pulse, 1.6));
        assert_eq!(at(&pulse, 1.3), 0.0);
        let band = Some((40.0, 120.0));
        let filtered = clip.pulse_with(0.1, band, Some(0.5), 0.8).unwrap();
        let hits = clip.onsets_with(band, Some(0.5), 0.8).unwrap();
        assert_eq!(hits.len(), 1);
        assert!((at(&filtered, 1.0 + hits[0]) - 1.0).abs() < 1e-9);
        // Evaluating again at the same time reads the same value.
        assert_eq!(at(&bass, 1.75), at(&bass, 1.75));
        std::fs::remove_dir_all(&directory).ok();
    }

    #[test]
    fn grid_patterns_follow_plays_trims_and_seeks() {
        let directory = std::env::temp_dir().join(format!("gaanim-grid-{}", std::process::id()));
        std::fs::create_dir_all(&directory).unwrap();
        let path = directory.join("loop.wav");
        write_wav(&path, 4.0, 0.5, 1.0);
        let mut scene = SceneModel::new(16.0, 9.0);
        let clip = scene.audio_until(&path, 3.25, 1.0, 0.0, 0.0).unwrap();
        let grid = clip.grid(Some(120.0), Some(0.25), 3).unwrap();
        assert_eq!(grid.confidence(), None);
        assert_eq!(
            grid.times(1, None).unwrap(),
            vec![0.25, 0.75, 1.25, 1.75, 2.25, 2.75]
        );
        assert_eq!(
            grid.times(2, Some(&[5, 1, 1])).unwrap(),
            vec![0.5, 1.5, 2.0, 3.0]
        );
        assert_eq!(grid.times(3, None).unwrap().len(), 18);
        assert!(grid.times(1, Some(&[])).unwrap().is_empty());
        assert!(grid.times(2, Some(&[6])).is_err());
        assert!(grid.times(0, None).is_err());
        assert!(grid.pulse(1, None, f64::NAN).is_err());
        assert!(clip.grid(Some(0.0), None, 4).is_err());
        let accent = grid.pulse(2, Some(&[1]), 0.1).unwrap();
        let phase = grid.phase();
        assert_eq!(at(&accent, 0.5), 0.0);
        scene.wait(1.0);
        scene
            .play_items(vec![PlayItem::Audio(clip.clone())])
            .unwrap();
        assert_eq!(at(&phase, 1.1), 0.0);
        assert_eq!(at(&phase, 2.0), 0.5);
        assert_eq!(at(&phase, 2.75), 0.0);
        assert_eq!(at(&accent, 1.25), 0.0);
        assert_eq!(at(&accent, 3.0), 1.0);
        assert!((at(&accent, 1.6) - (-1.0_f64).exp()).abs() < 1e-9);
        assert_eq!(at(&accent, 1.5), 1.0);
        assert_eq!(at(&accent, 4.25), 0.0);
        assert_eq!(at(&phase, 4.25), 0.0);
        scene.wait(4.0);
        scene.play_items(vec![PlayItem::Audio(clip)]).unwrap();
        assert_eq!(at(&accent, 5.5), 1.0);
        std::fs::remove_dir_all(&directory).ok();
    }

    #[test]
    fn spectrum_and_waveform_follow_the_clip() {
        let directory =
            std::env::temp_dir().join(format!("gaanim-audio-spectrum-{}", std::process::id()));
        std::fs::create_dir_all(&directory).unwrap();
        let path = directory.join("tone.wav");
        // An 80 Hz tone from 0.5 s to 1.0 s of the file.
        write_wav(&path, 2.0, 0.5, 1.0);
        let mut scene = SceneModel::new(16.0, 9.0);
        let clip = scene.audio(&path, None, 1.0, 0.0, 0.0).unwrap();
        let spectrum = clip
            .spectrum(6, 40.0, None, 0.0, SpectrumScale::Band)
            .unwrap();
        let shaped = clip
            .spectrum(6, 40.0, None, 0.0, SpectrumScale::Global)
            .unwrap();
        assert_eq!(spectrum.len(), 6);
        let wave = clip.waveform(5, 1.0, None, 0.0).unwrap();
        assert!(
            clip.spectrum(4, 100.0, Some(50.0), 0.0, SpectrumScale::Band)
                .is_err()
        );
        assert!(
            clip.spectrum(0, 40.0, None, 0.0, SpectrumScale::Band)
                .is_err()
        );
        scene
            .play_items(vec![PlayItem::Audio(clip.clone())])
            .unwrap();
        // The lowest band holds the 80 Hz tone; the top ones stay quiet.
        assert!(at(&spectrum[0], 0.75) > 0.5, "{}", at(&spectrum[0], 0.75));
        assert!(at(&spectrum[5], 0.75) < 0.1);
        // Against the loudest band the tone still fills the lowest one.
        assert!(at(&shaped[0], 0.75) > 0.5, "{}", at(&shaped[0], 0.75));
        assert!(at(&shaped[5], 0.75) < 0.01);
        // At 1.25 s the newest point is past the tone and the one a half
        // second older is inside it.
        assert!(at(&wave[4], 1.25) < 0.05);
        assert!(at(&wave[2], 1.25) > 0.5, "{}", at(&wave[2], 1.25));
        assert_eq!(at(&wave[0], 0.2), 0.0, "before the clip played");
        // The signed waveform swings both ways inside the tone.
        let scope = clip.samples(64, 0.0125).unwrap();
        let values: Vec<f64> = scope.iter().map(|point| at(point, 0.75)).collect();
        assert!(
            values.iter().any(|&v| v > 0.5) && values.iter().any(|&v| v < -0.5),
            "{values:?}"
        );
        assert!(
            scope.iter().all(|point| at(point, 0.2) == 0.0),
            "before the clip played"
        );
        std::fs::remove_dir_all(&directory).ok();
    }

    #[test]
    fn the_recipe_changes_with_the_play() {
        let directory =
            std::env::temp_dir().join(format!("gaanim-audio-recipe-{}", std::process::id()));
        std::fs::create_dir_all(&directory).unwrap();
        let path = directory.join("tone.wav");
        write_wav(&path, 1.0, 0.0, 1.0);
        let mut scene = SceneModel::new(16.0, 9.0);
        let clip = scene.audio(&path, None, 1.0, 0.0, 0.0).unwrap();
        let ScalarSource::Function(function) = clip.level(0.5, None).unwrap() else {
            panic!("audio signals are functions of time");
        };
        let before = function.recipe();
        scene.play_items(vec![PlayItem::Audio(clip)]).unwrap();
        assert_ne!(before, function.recipe());
        std::fs::remove_dir_all(&directory).ok();
    }
}
