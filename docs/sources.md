# Sources

Primary sources read for this release. Quotes in the README and code comments are from these
documents.

- OCC Bulletin 2026-54, "Super Intelligence: Supervisory Framework," November 4, 2026 (re-read
  November 23, 2026).
  https://www.occ.gov/news-issuances/bulletins/2026/bulletin-2026-54.html
  An examiner resource. The bulletin states that the framework "does not establish supervisory
  expectations for banks," that "It is intended as a resource to assist examiners in their
  supervisory activities," and that "Banks are not expected to use this document to assess their
  use of SI." Super Intelligence (SI) is the OCC's term; its footnote says it "refers to the
  technologies and systems previously encompassed by the term 'Artificial Intelligence' as defined
  in 15 USC 9401(3)" as well as their rapidly advancing capabilities.
- The framework itself (PDF linked from the bulletin as "Super Intelligence Supervisory Framework";
  the file's own title is "OCC Supervisory Framework for Bank Use of Super Intelligence"):
  https://www.occ.gov/news-issuances/news-releases/2026/nr-occ-2026-97a.pdf
  It uses "may" and "could" throughout. It never mentions self-approval; the nearest point is 2.3,
  "Where appropriate, the reviewer may be separate from the team that developed or owns the
  system."
  Used here: 1.1 (overarching principle), 2.1 (defined purpose and permitted use), 2.2 (risk
  classification), 2.3 (human-in-the-loop and human-on-the-loop controls), 2.4 (governance), 2.10
  (operational resilience), 2.11 (cybersecurity: non-human identities), 2.12 (performance
  monitoring), 2.14 (documentation and auditability), 3.1 and 3.2 (illustrative tiering and tier
  definitions).
- 91 FR 74279 (November 18, 2026), "Proposed Third-Party Risk Management Guidance; Extension of
  Comment Period" (OCC, Board, FDIC, NCUA). This notice only extends the comment period on the
  proposed interagency third-party risk management guidance (published September 15, 2026, 91 FR
  58536) to December 16, 2026. It is not the guidance itself, and the guidance is still a proposal.
  https://www.federalregister.gov/documents/2026/11/18/2026-23416/proposed-third-party-risk-management-guidance-extension-of-comment-period
  Background for the `provider` and `credentials` fields. The framework's 2.9 says banks "may define
  the scope of authority, identity, permitted tool use, data use and escalation limits for provider
  agents that interact with bank systems and data"; a manifest can be written for a provider's
  agent the same way as for an in-house one.
- NIST SP 2400-102e2026 (initial public draft, released November 9, 2026), "Adversarial Machine
  Learning: A Taxonomy and Terminology of Attacks and Mitigations," comments through December 18,
  2026:
  https://www.nist.gov/news-events/news/2026/11/adversarial-machine-learning-taxonomy-and-terminology-draft-nist-sp-2400
  A taxonomy and terminology of adversarial machine learning attacks and mitigations, with a focus
  on attacks on agentic SI systems. It is a security taxonomy, not an oversight or supervisory
  document. Background only, for attacks on agents whose effects (an unlisted tool call, an unlisted
  data read) the scope checks can catch after the fact.

Statistics:

- Wilson score interval: E. B. Wilson, "Probable Inference, the Law of Succession, and
  Statistical Inference," Journal of the American Statistical Association 22 (1927), 209-212.
- Zero-event upper bound: the exact Clopper-Pearson bound with no events, 1 - alpha^(1/n),
  approximated by the "rule of three" (3/n at 95%). Hanley and Lippman-Hand, "If nothing goes
  wrong, is everything all right?", JAMA 249 (1983), 1743-1745.
