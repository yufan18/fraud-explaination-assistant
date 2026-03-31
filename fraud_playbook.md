# Fraud Playbook

## Common fraud indicators
- High-risk IP addresses, TOR exit nodes, proxies, and VPN-heavy traffic can increase account takeover risk.
- Newly created devices combined with high-value transactions are stronger risk indicators than either signal alone.
- Recently created email accounts may suggest synthetic or throwaway identities.
- A burst of failed login attempts in the prior 24 hours may indicate credential stuffing or account takeover attempts.
- New payment instruments, especially first-seen cards on an account, can raise payment fraud risk.

## Suggested actions
- Low risk: approve with standard monitoring.
- Medium risk: request an OTP, step-up authentication, or add friction before approval.
- High risk: send to manual review, block, or require identity verification depending on fraud policy.

## Analyst notes
- Context matters. A single weak signal is rarely enough to justify a decline.
- Explanations should be concise, business-friendly, and grounded in observable signals.
- When possible, decisions should cite the highest-impact signals first.
