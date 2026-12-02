# Source paragraphs (full)

## P0001 | p.1 | heading

Fixed-Window Decoding for Streaming Recognition

## P0002 | p.1 | paragraph

Q. Smith, A. Doe

## P0003 | p.1 | heading

Fictional University

## P0004 | p.1 | heading

Abstract

## P0005 | p.1 | paragraph

Streaming recognizers must emit stable word boundaries within a 10 ms budget. Fixed-window decoders meet this latency but lose accuracy on difficult inputs. We propose a difficulty-aware decoder that keeps the window fixed and adds a local rescoring step. On three corpora, the word error rate drops from 9.5% to 7.1% on noisy speech, with no significant change on read speech (p = 0.58). The latency remains within the 10 ms budget.

## P0006 | p.1 | heading

1 Introduction

## P0007 | p.1-2 | paragraph

Streaming recognizers must emit stable word boundaries within a strict latency budget. The fixed-window decoder is the standard answer because its worst-case latency is predictable. However, previous work reported that accuracy degrades when the window is shortened to five frames [1]. Adaptive approaches adjust the window but give up worst-case guarantees [2], [3].

## P0008 | p.2 | heading

2 Method

## P0009 | p.2 | paragraph

The decoder keeps a fixed window of w frames. A rescoring step is applied only when the confidence is below a threshold tau. The expected latency is

## P0010 | p.2 | equation

L = w + p_r * c,   (1)

## P0011 | p.2 | paragraph

where p_r is the probability of rescoring and c is its cost. Because p_r is small (about 0.12), the expected latency stays within budget. This does not increase the worst-case latency.

## P0012 | p.2 | heading

3 Results

## P0013 | p.2 | caption

Table 1: Word error rate (%) by condition.

## P0014 | p.2 | table_row

Corpus | Baseline | Ours

## P0015 | p.2 | table_row

Read | 8.0 | 7.9

## P0016 | p.2 | table_row

Noisy | 9.5 | 7.1

## P0017 | p.3 | caption

Figure 1: Error rate versus window length for the baseline and the proposed decoder.

## P0018 | p.3 | paragraph

The noisy-speech gain is 2.4 points and is significant (p = 0.02), whereas the read-speech difference is not significant. Although the rescoring adds about 1.9% compute on average, latency stays within 10 ms.

## P0019 | p.3 | heading

4 Conclusion

## P0020 | p.3 | paragraph

We presented a difficulty-aware decoder that keeps the worst-case latency of the fixed-window decoder while reducing its error on noisy speech. The decoder was only evaluated with GIN backbones; other backbones were not tested.

## P0021 | p.3 | heading

References

## P0022 | p.3 | reference

[1] Lee, H. and Park, S. Fixed-window streaming Transformers. In Proc. ASRU, 2022.

## P0023 | p.3 | reference

[2] Chen, Y. Confidence-adaptive windows. arXiv, 2023.

## P0024 | p.3 | reference

[3] Wu, L. and Zhao, M. Latency-bounded decoding. NeurIPS, 2021.

