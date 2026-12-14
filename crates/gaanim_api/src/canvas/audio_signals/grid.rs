//! A steady musical grid in clip seconds. A pattern repeats once per bar.

use gaanim_animation::ScalarSource;
use gaanim_media::analysis::AnalysisError;
use gaanim_timeline::timeline::BeatGrid;

use super::{AudioClip, each_play, last_hit};

/// A grid tied to all plays of one audio clip, including future plays.
#[derive(Debug, Clone)]
pub struct AudioGrid {
    clip: AudioClip,
    tempo: BeatGrid,
    confidence: Option<f64>,
    file_duration: f64,
    length: f64,
}

impl AudioClip {
    /// Estimate the beat when `bpm` is absent. A manual tempo starts at 0.
    /// An explicit offset anchors the first bar in either case.
    pub fn grid(
        &self,
        bpm: Option<f64>,
        offset: Option<f64>,
        beats_per_bar: u32,
    ) -> Result<AudioGrid, AnalysisError> {
        use AnalysisError::InvalidGrid;
        if !(1..=64).contains(&beats_per_bar) {
            return Err(InvalidGrid("beats_per_bar must be between 1 and 64"));
        }
        if offset.is_some_and(|v| !v.is_finite() || v < 0.0) {
            return Err(InvalidGrid("offset must be finite and non-negative"));
        }
        let (bpm, first, confidence) = match bpm {
            Some(bpm) if bpm > 0.0 && bpm <= 400.0 && (60.0 / bpm).is_finite() => (bpm, 0.0, None),
            Some(_) => return Err(InvalidGrid("bpm must be positive and at most 400")),
            None => {
                let estimate = self.tempo(60.0, 200.0)?;
                (estimate.bpm, estimate.offset, Some(estimate.confidence))
            }
        };
        let file_duration = self.analysis()?.duration;
        let track = &self.track;
        let available = (file_duration - track.source_offset).max(0.0);
        let span = track.source_duration.unwrap_or(available).min(available);
        let mut length = track.duration.unwrap_or(span / track.speed);
        if !track.looping || span == 0.0 {
            length = length.min(span / track.speed);
        }
        Ok(AudioGrid {
            clip: self.clone(),
            tempo: BeatGrid {
                bpm,
                offset: offset.unwrap_or(first),
                beats_per_bar,
            },
            confidence,
            file_duration,
            length,
        })
    }
}

impl AudioGrid {
    /// Tempo with an offset relative to the start of the clip.
    pub fn tempo(&self) -> BeatGrid {
        self.tempo
    }

    /// Strength of the detected beat, or `None` for a manual tempo.
    pub fn confidence(&self) -> Option<f64> {
        self.confidence
    }

    /// Clip seconds of selected zero-based steps in every bar, in order.
    /// `None` plays all subdivisions. An empty slice plays none.
    pub fn times(
        &self,
        subdivision: u32,
        steps: Option<&[u32]>,
    ) -> Result<Vec<f64>, AnalysisError> {
        if !(1..=64).contains(&subdivision) {
            return Err(AnalysisError::InvalidGrid(
                "subdivision must be between 1 and 64",
            ));
        }
        let count = self.tempo.beats_per_bar * subdivision;
        let mut pattern = match steps {
            None => (0..count).collect(),
            Some(steps) => steps.to_vec(),
        };
        pattern.sort_unstable();
        pattern.dedup();
        if pattern.last().is_some_and(|&step| step >= count) {
            return Err(AnalysisError::InvalidGrid(
                "steps must be in [0, beats_per_bar * subdivision)",
            ));
        }
        if pattern.is_empty() {
            return Ok(Vec::new());
        }
        // Compute from the absolute step to avoid drift over long tracks.
        Ok((0_u64..)
            .flat_map(|bar| {
                pattern
                    .iter()
                    .map(move |&step| bar * u64::from(count) + u64::from(step))
            })
            .map(|step| {
                self.tempo
                    .time_of_beat(step as f64 / f64::from(subdivision))
            })
            .take_while(|&time| time < self.length)
            .collect())
    }

    /// Exponentially decaying flash on every selected step, even in silence.
    pub fn pulse(
        &self,
        subdivision: u32,
        steps: Option<&[u32]>,
        decay: f64,
    ) -> Result<ScalarSource, AnalysisError> {
        if !decay.is_finite() || decay <= 0.0 {
            return Err(AnalysisError::InvalidDecay(decay));
        }
        let times = self.times(subdivision, steps)?;
        Ok(self.signal(
            format!("pulse:{subdivision}:{steps:?}:{decay}"),
            move |local| {
                let hit = last_hit(&times, local)?;
                Some((-(local - hit).max(0.0) / decay).exp())
            },
        ))
    }

    /// Fraction of the current bar elapsed, zero before the first bar.
    pub fn phase(&self) -> ScalarSource {
        let bar = self.tempo.beat() * f64::from(self.tempo.beats_per_bar);
        let first = self.tempo.offset;
        self.signal("phase".into(), move |local| {
            let position = (local - first).max(0.0) / bar;
            let phase = position.fract();
            Some(if 1.0 - phase < 1e-12 { 0.0 } else { phase })
        })
    }

    fn signal(
        &self,
        name: String,
        read: impl Fn(f64) -> Option<f64> + Send + Sync + 'static,
    ) -> ScalarSource {
        let plays = self.clip.plays.clone();
        let duration = self.file_duration;
        self.clip.source(
            move |time| {
                each_play(&plays, |track| {
                    track.source_time(time, duration)?;
                    read(time - track.start_time)
                })
            },
            format!("grid:{:?}:{name}", self.tempo),
        )
    }
}
