//! ReplicantSynth Modular Real-Time DSP Engine
//!
//! Combines the **Elektron Syntakt** 8-encoder / 16-step p-lock groovebox workflow
//! with **M-VAVE FM1**-style hot-swappable synthesis machines.
//!
//! Strict Real-Time Safety:
//! - Zero heap allocations inside `process_block` / `process_sample`.
//! - Flush-to-zero / NaN-safe nonlinearities and resonant filters.

use core::f32::consts::TAU;

#[inline(always)]
fn flush_denormal(x: f32) -> f32 {
    if !x.is_finite() || x.abs() < 1e-20 {
        0.0
    } else {
        x
    }
}

#[inline(always)]
fn soft_clip(x: f32) -> f32 {
    let x = flush_denormal(x);
    x.tanh()
}

#[inline(always)]
fn midi_to_hz(note: u8) -> f32 {
    440.0 * 2.0_f32.powf((note as f32 - 69.0) / 12.0)
}

/// Hot-swappable synthesis engine ("Machine") loaded into any ReplicantSynth track.
/// Maps directly to the 8 physical rotary encoders (`ENC1..ENC8`).
pub trait SynthMachine: Send {
    fn name(&self) -> &'static str;
    fn param_names(&self) -> [&'static str; 8];
    fn set_param(&mut self, index: usize, value: f32);
    fn get_param(&self, index: usize) -> f32;
    fn note_on(&mut self, note: u8, velocity: f32);
    fn note_off(&mut self);
    fn process_sample(&mut self, sample_rate: f32) -> (f32, f32);
}

/// 1. M-VAVE FM1-inspired 4-Operator FM Synthesizer Machine.
pub struct Fm4OpMachine {
    params: [f32; 8], // [Algo, Ratio, ModIndex, Feedback, Attack, Decay, Detune, Level]
    phase: [f32; 4],
    freq: f32,
    env: f32,
    gate: bool,
    vel: f32,
    last_op4: f32,
}

impl Fm4OpMachine {
    pub fn new() -> Self {
        Self {
            params: [0.0, 0.25, 0.55, 0.2, 0.01, 0.45, 0.1, 0.85],
            phase: [0.0; 4],
            freq: 220.0,
            env: 0.0,
            gate: false,
            vel: 0.0,
            last_op4: 0.0,
        }
    }
}

impl Default for Fm4OpMachine {
    fn default() -> Self {
        Self::new()
    }
}

impl SynthMachine for Fm4OpMachine {
    fn name(&self) -> &'static str {
        "FM-4OP"
    }

    fn param_names(&self) -> [&'static str; 8] {
        ["ALGO", "RATIO", "INDEX", "FDBK", "ATK", "DECAY", "DETUNE", "LEVEL"]
    }

    fn set_param(&mut self, index: usize, value: f32) {
        if index < 8 {
            self.params[index] = value.clamp(0.0, 1.0);
        }
    }

    fn get_param(&self, index: usize) -> f32 {
        self.params.get(index).copied().unwrap_or(0.0)
    }

    fn note_on(&mut self, note: u8, velocity: f32) {
        self.freq = midi_to_hz(note);
        self.vel = velocity.clamp(0.05, 1.0);
        self.gate = true;
        self.env = 1.0;
    }

    fn note_off(&mut self) {
        self.gate = false;
    }

    fn process_sample(&mut self, sr: f32) -> (f32, f32) {
        let decay_coeff = (-1.0 / ((0.03 + self.params[5] * 1.8) * sr)).exp();
        self.env = flush_denormal(self.env * decay_coeff);
        if self.env <= 1e-5 {
            return (0.0, 0.0);
        }

        let ratios = [1.0, 1.0 + (self.params[1] * 7.0).round(), 2.0, 3.0 + self.params[6] * 0.05];
        for i in 0..4 {
            self.phase[i] = (self.phase[i] + self.freq * ratios[i] / sr) % 1.0;
        }

        let idx = self.params[2] * 6.0 * self.env;
        let fb = self.params[3] * 1.8;
        let op4 = (self.phase[3] * TAU + fb * self.last_op4).sin();
        self.last_op4 = flush_denormal(op4);
        let op3 = (self.phase[2] * TAU + idx * op4).sin();
        let op2 = (self.phase[1] * TAU + idx * op3).sin();
        let algo = (self.params[0] * 3.0) as u8;
        let out = match algo {
            0 => (self.phase[0] * TAU + idx * op2).sin(),               // Serial 4->3->2->1
            1 => (self.phase[0] * TAU + idx * (op2 + op3) * 0.5).sin(), // Y-branch
            2 => 0.5 * ((self.phase[0] * TAU + idx * op2).sin() + op3), // Dual carrier
            _ => 0.25 * (self.phase[0].sin() + op2 + op3 + op4),        // Additive organ
        };
        let s = soft_clip(out * self.env * self.vel * self.params[7]);
        (s, s)
    }
}

/// 2. Replicant303-inspired Acid Bassline Machine (Saw/Square + ZDF Resonant Lowpass).
pub struct Acid303Machine {
    params: [f32; 8], // [Wave, Cutoff, Reso, EnvMod, Decay, Accent, Drive, Level]
    phase: f32,
    freq: f32,
    env: f32,
    lp1: f32,
    lp2: f32,
    vel: f32,
}

impl Acid303Machine {
    pub fn new() -> Self {
        Self {
            params: [0.0, 0.35, 0.65, 0.7, 0.35, 0.5, 0.4, 0.85],
            phase: 0.0,
            freq: 65.41,
            env: 0.0,
            lp1: 0.0,
            lp2: 0.0,
            vel: 0.0,
        }
    }
}

impl Default for Acid303Machine {
    fn default() -> Self {
        Self::new()
    }
}

impl SynthMachine for Acid303Machine {
    fn name(&self) -> &'static str {
        "ACID-303"
    }

    fn param_names(&self) -> [&'static str; 8] {
        ["WAVE", "CUTOFF", "RESO", "ENVMOD", "DECAY", "ACCENT", "DRIVE", "LEVEL"]
    }

    fn set_param(&mut self, index: usize, value: f32) {
        if index < 8 {
            self.params[index] = value.clamp(0.0, 1.0);
        }
    }

    fn get_param(&self, index: usize) -> f32 {
        self.params.get(index).copied().unwrap_or(0.0)
    }

    fn note_on(&mut self, note: u8, velocity: f32) {
        self.freq = midi_to_hz(note);
        self.vel = velocity.clamp(0.05, 1.0);
        self.env = 1.0;
    }

    fn note_off(&mut self) {}

    fn process_sample(&mut self, sr: f32) -> (f32, f32) {
        let decay = (-1.0 / ((0.05 + self.params[4] * 0.9) * sr)).exp();
        self.env = flush_denormal(self.env * decay);
        if self.env <= 1e-5 {
            return (0.0, 0.0);
        }
        self.phase = (self.phase + self.freq / sr) % 1.0;
        let saw = 2.0 * self.phase - 1.0;
        let sqr = if self.phase < 0.5 { 1.0 } else { -1.0 };
        let osc = saw * (1.0 - self.params[0]) + sqr * self.params[0];

        let cutoff_hz = (80.0 * (120.0_f32).powf((self.params[1] + self.params[3] * self.env).clamp(0.0, 1.0)))
            .min(sr * 0.42);
        let g = (core::f32::consts::PI * cutoff_hz / sr).tan().min(0.95);
        let k = self.params[2] * 3.4;
        let inp = osc - k * self.lp2;
        self.lp1 = flush_denormal(self.lp1 + g * (inp - self.lp1));
        self.lp2 = flush_denormal(self.lp2 + g * (self.lp1 - self.lp2));

        let drive = 1.0 + self.params[6] * 4.0;
        let s = soft_clip(self.lp2 * drive * self.env * self.vel * self.params[7]);
        (s, s)
    }
}

/// 3. Syntakt-inspired Drum Synthesis Machine (Kick / Tom / Snare / Perc).
pub struct DrumSynthMachine {
    params: [f32; 8], // [Tune, Sweep, Decay, Noise, Click, Drive, Pan, Level]
    phase: f32,
    env: f32,
    pitch_env: f32,
    rng: u32,
    vel: f32,
}

impl DrumSynthMachine {
    pub fn new() -> Self {
        Self {
            params: [0.25, 0.75, 0.4, 0.15, 0.35, 0.35, 0.5, 0.9],
            phase: 0.0,
            env: 0.0,
            pitch_env: 0.0,
            rng: 0x1337_BEEF,
            vel: 0.0,
        }
    }

    #[inline(always)]
    fn next_noise(&mut self) -> f32 {
        let mut x = self.rng;
        x ^= x << 13;
        x ^= x >> 17;
        x ^= x << 5;
        self.rng = x;
        (x as f32 / u32::MAX as f32) * 2.0 - 1.0
    }
}

impl Default for DrumSynthMachine {
    fn default() -> Self {
        Self::new()
    }
}

impl SynthMachine for DrumSynthMachine {
    fn name(&self) -> &'static str {
        "SYN-DRUM"
    }

    fn param_names(&self) -> [&'static str; 8] {
        ["TUNE", "SWEEP", "DECAY", "NOISE", "CLICK", "DRIVE", "PAN", "LEVEL"]
    }

    fn set_param(&mut self, index: usize, value: f32) {
        if index < 8 {
            self.params[index] = value.clamp(0.0, 1.0);
        }
    }

    fn get_param(&self, index: usize) -> f32 {
        self.params.get(index).copied().unwrap_or(0.0)
    }

    fn note_on(&mut self, _note: u8, velocity: f32) {
        self.vel = velocity.clamp(0.05, 1.0);
        self.env = 1.0;
        self.pitch_env = 1.0;
        self.phase = 0.0;
    }

    fn note_off(&mut self) {}

    fn process_sample(&mut self, sr: f32) -> (f32, f32) {
        let amp_dec = (-1.0 / ((0.04 + self.params[2] * 0.7) * sr)).exp();
        let pit_dec = (-1.0 / (0.025 * sr)).exp();
        self.env = flush_denormal(self.env * amp_dec);
        self.pitch_env = flush_denormal(self.pitch_env * pit_dec);
        if self.env <= 1e-5 {
            return (0.0, 0.0);
        }
        let base_hz = 38.0 + self.params[0] * 140.0;
        let hz = base_hz + self.params[1] * 260.0 * self.pitch_env;
        self.phase = (self.phase + hz / sr) % 1.0;
        let body = (self.phase * TAU).sin();
        let noise = self.next_noise() * self.params[3] * self.env;
        let click = self.next_noise() * self.params[4] * self.pitch_env;
        let drive = 1.0 + self.params[5] * 3.5;
        let mono = soft_clip((body + noise + click) * drive * self.env * self.vel * self.params[7]);
        let pan = self.params[6];
        (mono * (1.0 - pan).sqrt(), mono * pan.sqrt())
    }
}

/// A single Elektron Syntakt-style step with optional parameter locks (p-locks).
#[derive(Clone, Copy)]
pub struct Step {
    pub active: bool,
    pub note: u8,
    pub velocity: f32,
    pub plocks: [Option<f32>; 8],
}

impl Default for Step {
    fn default() -> Self {
        Self {
            active: false,
            note: 48,
            velocity: 0.85,
            plocks: [None; 8],
        }
    }
}

/// One track holding a hot-swappable `SynthMachine` and a 16-step pattern.
pub struct Track {
    pub machine: Box<dyn SynthMachine>,
    pub steps: [Step; 16],
    pub muted: bool,
}

impl Track {
    pub fn new(machine: Box<dyn SynthMachine>) -> Self {
        Self {
            machine,
            steps: [Step::default(); 16],
            muted: false,
        }
    }

    pub fn load_machine(&mut self, machine: Box<dyn SynthMachine>) {
        self.machine = machine;
    }

    pub fn trigger_step(&mut self, step_idx: usize) {
        if self.muted {
            return;
        }
        let st = self.steps[step_idx % 16];
        if st.active {
            for (i, lock) in st.plocks.iter().enumerate() {
                if let Some(v) = lock {
                    self.machine.set_param(i, *v);
                }
            }
            self.machine.note_on(st.note, st.velocity);
        }
    }
}

/// Multi-track ReplicantSynth Groovebox Engine (8 tracks, 16-step clock, master limiter).
pub struct ReplicantSynthHost {
    pub tracks: Vec<Track>,
    pub bpm: f32,
    pub sample_rate: f32,
    step_samples: usize,
    sample_counter: usize,
    pub current_step: usize,
}

impl ReplicantSynthHost {
    pub fn new(sample_rate: f32, bpm: f32) -> Self {
        let mut tracks = Vec::with_capacity(8);
        tracks.push(Track::new(Box::new(DrumSynthMachine::new())));
        tracks.push(Track::new(Box::new(Acid303Machine::new())));
        tracks.push(Track::new(Box::new(Fm4OpMachine::new())));
        tracks.push(Track::new(Box::new(Fm4OpMachine::new())));
        let mut host = Self {
            tracks,
            bpm,
            sample_rate,
            step_samples: 1,
            sample_counter: 0,
            current_step: 0,
        };
        host.set_bpm(bpm);
        host
    }

    pub fn set_bpm(&mut self, bpm: f32) {
        self.bpm = bpm.clamp(40.0, 240.0);
        // 16th-note duration in samples
        self.step_samples = ((self.sample_rate * 60.0) / (self.bpm * 4.0)).max(1.0) as usize;
    }

    /// Real-time audio callback (zero allocations, NaN/denormal safe).
    pub fn process_block(&mut self, out_l: &mut [f32], out_r: &mut [f32]) {
        let n = out_l.len().min(out_r.len());
        for i in 0..n {
            if self.sample_counter == 0 {
                for tr in &mut self.tracks {
                    tr.trigger_step(self.current_step);
                }
                self.current_step = (self.current_step + 1) % 16;
            }
            self.sample_counter += 1;
            if self.sample_counter >= self.step_samples {
                self.sample_counter = 0;
            }

            let mut mix_l = 0.0_f32;
            let mut mix_r = 0.0_f32;
            for tr in &mut self.tracks {
                if !tr.muted {
                    let (l, r) = tr.machine.process_sample(self.sample_rate);
                    mix_l += l;
                    mix_r += r;
                }
            }
            out_l[i] = soft_clip(mix_l * 0.5);
            out_r[i] = soft_clip(mix_r * 0.5);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn machines_produce_finite_audio_and_hotswap() {
        let mut host = ReplicantSynthHost::new(48_000.0, 130.0);
        // Program a 4-on-the-floor kick + acid bass + FM stab with p-locks
        for s in (0..16).step_by(4) {
            host.tracks[0].steps[s].active = true;
            host.tracks[1].steps[s].active = true;
            host.tracks[1].steps[s].note = 36 + (s as u8 % 12);
            host.tracks[1].steps[s].plocks[1] = Some(0.2 + 0.05 * s as f32);
        }
        host.tracks[2].steps[2].active = true;
        host.tracks[2].steps[2].note = 60;

        let mut l = [0.0_f32; 2048];
        let mut r = [0.0_f32; 2048];
        host.process_block(&mut l, &mut r);

        let peak = l.iter().chain(r.iter()).fold(0.0_f32, |a, &b| a.max(b.abs()));
        assert!(peak > 0.05 && peak <= 1.0, "unexpected peak: {peak}");
        assert!(l.iter().all(|x| x.is_finite()) && r.iter().all(|x| x.is_finite()));

        // Hot-swap track 2 from FM-4OP to ACID-303 (M-VAVE FM1 modular engine swap)
        host.tracks[2].load_machine(Box::new(Acid303Machine::new()));
        assert_eq!(host.tracks[2].machine.name(), "ACID-303");
        host.process_block(&mut l, &mut r);
        assert!(l.iter().all(|x| x.is_finite()));
    }
}
