//! Filtro local de PCM s16le mono a 19,2 kHz. Sin red ni acceso a dispositivos.
#![forbid(unsafe_code)]
use std::io::{self, Read, Write};

const LIMIT: usize = 19200 * 2 * 90;

fn process(data: &mut [u8]) -> io::Result<()> {
    if data.len() > LIMIT || data.len() % 2 != 0 {
        return Err(io::Error::new(io::ErrorKind::InvalidData, "PCM inválido"));
    }
    let (mut prev, mut high, mut envelope): (f64, f64, f64) = (0., 0., 0.);
    let mut delay = [0.; 269];
    for (i, pair) in data.chunks_exact_mut(2).enumerate() {
        let x = i16::from_le_bytes([pair[0], pair[1]]) as f64 / 32768.;
        high = x - prev + 0.982 * high;
        prev = x;
        envelope = high.abs().max(envelope * 0.99945);
        let current = high * 1.55 / (1. + 0.85 * envelope);
        let pos = i % delay.len();
        let mixed = current + 0.055 * delay[pos];
        delay[pos] = current;
        let result = (mixed.clamp(-0.93, 0.93) * 32767.) as i16;
        pair.copy_from_slice(&result.to_le_bytes());
    }
    Ok(())
}

fn main() -> io::Result<()> {
    let mut data = Vec::new();
    io::stdin()
        .lock()
        .take((LIMIT + 1) as u64)
        .read_to_end(&mut data)?;
    process(&mut data)?;
    io::stdout().lock().write_all(&data)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn silent() {
        let mut data = [0; 1000];
        process(&mut data).unwrap();
        assert!(data.iter().all(|&b| b == 0));
    }
    #[test]
    fn rejects_invalid() {
        assert!(process(&mut [0; 3]).is_err());
        assert!(process(&mut vec![0; LIMIT + 2]).is_err());
    }
    #[test]
    fn limits_both_signs() {
        let mut pcm = [0, 128, 255, 127].repeat(1024);
        process(&mut pcm).unwrap();
        let samples: Vec<_> = pcm
            .chunks_exact(2)
            .map(|b| i16::from_le_bytes([b[0], b[1]]))
            .collect();
        assert!(samples.iter().all(|x| x.unsigned_abs() <= 30474));
        assert!(samples[0] < 0 && samples[1] > 0);
    }
}
