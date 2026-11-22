# Sources

Primary sources read for this release. Quotes in the README and code comments are from these
documents.

- OCC Bulletin 2026-54, "Super Intelligence: Supervisory Framework," November 4, 2026.
  https://www.occ.gov/news-issuances/bulletins/2026/bulletin-2026-54.html
  The bulletin states that the framework "does not establish supervisory expectations for banks"
  and that "Banks are not expected to use this document to assess their use of SI."
- OCC, "Supervisory Framework for Bank Use of Super Intelligence" (the framework itself, PDF):
  https://www.occ.gov/news-issuances/news-releases/2026/nr-occ-2026-97a.pdf
  Used here: 1.1 (overarching principle), 2.1 (defined purpose and permitted use), 2.2 (risk
  classification), 2.3 (human-in-the-loop and human-on-the-loop controls), 2.4 (governance), 2.10
  (operational resilience), 2.11 (cybersecurity: non-human identities), 2.12 (performance
  monitoring), 2.14 (documentation and auditability), 3.1 and 3.2 (illustrative tiering and tier
  definitions).
- Proposed interagency third-party risk management guidance (OCC, Board, FDIC, NCUA), comment
  period extended to December 16, 2026, 91 FR 74279:
  https://www.federalregister.gov/documents/2026/11/18/2026-23416/proposed-third-party-risk-management-guidance-extension-of-comment-period
  Relevant to the `provider` and `credentials` fields. The framework's 2.9 says banks "may define
  the scope of authority, identity, permitted tool use, data use and escalation limits for provider
  agents that interact with bank systems and data"; a manifest can be written for a provider's
  agent the same way as for an in-house one.
- NIST SP 2400-102e2026 (initial public draft), "Adversarial Machine Learning: A Taxonomy and
  Terminology of Attacks and Mitigations," comments through December 18, 2026:
  https://www.nist.gov/news-events/news/2026/11/adversarial-machine-learning-taxonomy-and-terminology-draft-nist-sp-2400
  Background for the prompt-injection and excessive-agency cases the scope checks are meant to
  catch after the fact.

Statistics:

- Wilson score interval: E. B. Wilson, "Probable Inference, the Law of Succession, and
  Statistical Inference," Journal of the American Statistical Association 22 (1927), 209-212.
- Zero-event upper bound: the exact Clopper-Pearson bound with no events, 1 - alpha^(1/n),
  approximated by the "rule of three" (3/n at 95%). Hanley and Lippman-Hand, "If nothing goes
  wrong, is everything all right?", JAMA 249 (1983), 1743-1745.
