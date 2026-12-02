# 双语对照译文

来源：assets/fixture/source.txt（虚构论文，仅用于演示）｜目标语言：中文｜段落数：24｜术语表：glossary.txt（制表符分隔，10 条锁定）

## P0001 | p.1 | heading

**原文**
Fixed-Window Decoding for Streaming Recognition

**译文**
面向流式识别的固定窗解码

**注**
题名按“面向 X 的 Y”结构改写，保留“固定窗解码”“流式识别”两个锁定术语。

## P0002 | p.1 | paragraph

**原文**
Q. Smith, A. Doe

**译文**
Q. Smith, A. Doe

**注**
作者姓名保留原文。

## P0003 | p.1 | heading

**原文**
Fictional University

**译文**
Fictional University（虚构大学）

**注**
机构名保留原文，括号内给出示意译名。

## P0004 | p.1 | heading

**原文**
Abstract

**译文**
摘要

## P0005 | p.1 | paragraph

**原文**
Streaming recognizers must emit stable word boundaries within a 10 ms budget. Fixed-window decoders meet this latency but lose accuracy on difficult inputs. We propose a difficulty-aware decoder that keeps the window fixed and adds a local rescoring step. On three corpora, the word error rate drops from 9.5% to 7.1% on noisy speech, with no significant change on read speech (p = 0.58). The latency remains within the 10 ms budget.

**译文**
流式识别器必须在 10 ms 的延迟预算内给出稳定的词边界。固定窗解码器能够满足这一延迟，但在困难输入上会损失准确率。我们提出一种难度感知解码器：它保持窗口不变，并增加一个局部的重打分步骤。在三个语料库上，词错误率在噪声语音上从 9.5% 降至 7.1%，而在朗读语音上没有显著变化（p = 0.58）。延迟仍保持在 10 ms 的延迟预算之内。

**注**
“difficulty-aware”译为“难度感知”，与后文“only when the confidence is below a threshold”呼应。

## P0006 | p.1 | heading

**原文**
1 Introduction

**译文**
1 引言

## P0007 | p.1-2 | paragraph

**原文**
Streaming recognizers must emit stable word boundaries within a strict latency budget. The fixed-window decoder is the standard answer because its worst-case latency is predictable. However, previous work reported that accuracy degrades when the window is shortened to five frames [1]. Adaptive approaches adjust the window but give up worst-case guarantees [2], [3].

**译文**
流式识别器必须在严格的延迟预算内给出稳定的词边界。固定窗解码器是标准做法，因为其最坏情况延迟是可以预测的。然而，已有工作报告称，当窗口缩短到五帧时，准确率会下降 [1]。自适应方法会调整窗口，但放弃了最坏情况下的保证 [2], [3]。

**注**
本段由第 1 页末与第 2 页首两段文本拼接而成（原词 “short-ened” 跨页断词已合并）。“five frames”原文为英文数词，译文同样用汉字“五帧”。

## P0008 | p.2 | heading

**原文**
2 Method

**译文**
2 方法

## P0009 | p.2 | paragraph

**原文**
The decoder keeps a fixed window of w frames. A rescoring step is applied only when the confidence is below a threshold tau. The expected latency is

**译文**
解码器保持一个 w 帧的固定窗口。仅当置信度低于阈值 tau 时，才会施加一次重打分步骤。期望延迟为

**注**
本段以冒号式引出语结束，译文保留“期望延迟为”的悬垂结构，与下一段公式衔接。

## P0010 | p.2 | equation

**原文**
L = w + p_r * c,   (1)

**译文**
L = w + p_r * c,   (1)

**注**
公式原样保留，编号 (1) 不变。

## P0011 | p.2 | paragraph

**原文**
where p_r is the probability of rescoring and c is its cost. Because p_r is small (about 0.12), the expected latency stays within budget. This does not increase the worst-case latency.

**译文**
其中 p_r 是触发重打分的概率，c 是重打分的代价。由于 p_r 很小（约为 0.12），期望延迟仍保持在预算之内。这不会增加最坏情况延迟。

**注**
“its cost”指代重打分的代价，译文补出“重打分的”以明确指代。

## P0012 | p.2 | heading

**原文**
3 Results

**译文**
3 实验结果

## P0013 | p.2 | caption

**原文**
Table 1: Word error rate (%) by condition.

**译文**
表 1：各条件下的词错误率（%）。

## P0014 | p.2 | table_row

**原文**
Corpus | Baseline | Ours

**译文**
语料库 | 基线 | 本文方法

## P0015 | p.2 | table_row

**原文**
Read | 8.0 | 7.9

**译文**
朗读语音 | 8.0 | 7.9

## P0016 | p.2 | table_row

**原文**
Noisy | 9.5 | 7.1

**译文**
噪声语音 | 9.5 | 7.1

## P0017 | p.3 | caption

**原文**
Figure 1: Error rate versus window length for the baseline and the proposed decoder.

**译文**
图 1：基线解码器与本文解码器的错误率随窗口长度的变化。

## P0018 | p.3 | paragraph

**原文**
The noisy-speech gain is 2.4 points and is significant (p = 0.02), whereas the read-speech difference is not significant. Although the rescoring adds about 1.9% compute on average, latency stays within 10 ms.

**译文**
噪声语音上的收益为 2.4 个百分点，且具有统计显著性（p = 0.02）；而朗读语音上的差异并不显著。尽管重打分平均增加约 1.9% 的计算量，延迟仍保持在 10 ms 以内。

**注**
“points”指百分点的差值，译为“个百分点”；原文 “differ-ence” 为提取时残留的断词，已按 difference 理解。

## P0019 | p.3 | heading

**原文**
4 Conclusion

**译文**
4 结论

## P0020 | p.3 | paragraph

**原文**
We presented a difficulty-aware decoder that keeps the worst-case latency of the fixed-window decoder while reducing its error on noisy speech. The decoder was only evaluated with GIN backbones; other backbones were not tested.

**译文**
我们提出了一种难度感知解码器，它在保持固定窗解码器的最坏情况延迟的同时，降低了其在噪声语音上的错误率。该解码器仅在 GIN 骨干网络上进行了评估；其他骨干网络未经测试。

**注**
“only”的限定范围是骨干网络种类，译文用“仅……进行了评估”保留这一限定，不要译成“只有 GIN 有效”。

## P0021 | p.3 | heading

**原文**
References

**译文**
参考文献

## P0022 | p.3 | reference

**原文**
[1] Lee, H. and Park, S. Fixed-window streaming Transformers. In Proc. ASRU, 2022.

**译文**
[1] Lee, H. and Park, S. Fixed-window streaming Transformers. In Proc. ASRU, 2022.

**注**
参考文献条目按惯例保留原文，不翻译，便于检索。

## P0023 | p.3 | reference

**原文**
[2] Chen, Y. Confidence-adaptive windows. arXiv, 2023.

**译文**
[2] Chen, Y. Confidence-adaptive windows. arXiv, 2023.

**注**
参考文献条目按惯例保留原文，不翻译，便于检索。

## P0024 | p.3 | reference

**原文**
[3] Wu, L. and Zhao, M. Latency-bounded decoding. NeurIPS, 2021.

**译文**
[3] Wu, L. and Zhao, M. Latency-bounded decoding. NeurIPS, 2021.

**注**
参考文献条目按惯例保留原文，不翻译，便于检索。
