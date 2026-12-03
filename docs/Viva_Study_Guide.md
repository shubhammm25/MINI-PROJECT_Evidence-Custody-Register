# Viva Study Guide — Case Study 03

1. **What is hashing?**  
   Hashing passes arbitrary-sized input bytes through a deterministic mathematical function to produce a fixed-length digest (for SHA-256, 256 bits / 64 hex characters). Any change to the input—even flipping one bit—produces a completely different digest (avalanche effect).

2. **Why is SHA-256 not encryption?**  
   Encryption is **two-way** and uses a secret key so ciphertext can be decrypted back into plaintext. SHA-256 is **one-way** (no key, lossy fixed-size output from arbitrarily large inputs) and is designed to be preimage-resistant, so you cannot reverse or "decrypt" a hash back into the original file.

3. **What does a hash mismatch indicate?**  
   It indicates that the byte sequence of the file currently being hashed differs from the bytes that produced the recorded baseline hash—due to modification, corruption, truncation, or comparing the wrong file.

4. **Why append-only events?**  
   In a chain of custody, history must remain auditable. If new events could overwrite or delete earlier ones, mistakes or tampering could be hidden. Append-only logging (`"a"` mode with sequential `sequence_no`) preserves every prior transfer; corrections are added as new follow-up entries rather than rewriting history.

5. **What cannot a hash prove?**  
   A hash cannot prove **who** handled or submitted the device/file, **when** or **how** it was collected, whether collection was **lawful/authorized**, or that evidence is **legally admissible**.

6. **Which memo claim was real but overstated?**  
   `hashlib.file_digest()` really exists in Python's standard library (added in Python 3.11) for hashing open binary files (`hashlib.file_digest(f, "sha256")`), so that API claim was real—but the memo overstated its significance by framing standard hashing in a context of fictional forensic certifications and automatic legal admissibility.
