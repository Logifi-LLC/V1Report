import { Resend } from 'resend';
import type { SubscribeConfig } from './config';
import { createSignedToken } from './tokens';

export type ResendAudienceClient = {
  createPendingContact: (email: string) => Promise<{ id?: string }>;
  confirmContact: (email: string) => Promise<void>;
  unsubscribeContact: (email: string) => Promise<void>;
  sendConfirmationEmail: (email: string) => Promise<void>;
};

function unsubscribeHeaders(unsubscribeUrl: string): Record<string, string> {
  return {
    'List-Unsubscribe': `<${unsubscribeUrl}>`,
    'List-Unsubscribe-Post': 'List-Unsubscribe=One-Click',
  };
}

export function createResendAudienceClient(
  config: SubscribeConfig
): ResendAudienceClient {
  const resend = new Resend(config.resendApiKey);

  return {
    async createPendingContact(email: string) {
      const { data, error } = await resend.contacts.create({
        email,
        unsubscribed: true,
        audienceId: config.audienceId,
      });
      if (error) {
        // Already exists is fine; we still send a fresh confirm email.
        const message = (error.message || '').toLowerCase();
        if (
          message.includes('already') ||
          message.includes('exists') ||
          message.includes('duplicate')
        ) {
          return { id: undefined };
        }
        throw new Error(error.message || 'Could not add contact.');
      }
      return { id: data?.id };
    },

    async confirmContact(email: string) {
      const { error } = await resend.contacts.update({
        email,
        audienceId: config.audienceId,
        unsubscribed: false,
      });
      if (error) {
        throw new Error(error.message || 'Could not confirm contact.');
      }
    },

    async unsubscribeContact(email: string) {
      const { error } = await resend.contacts.update({
        email,
        audienceId: config.audienceId,
        unsubscribed: true,
      });
      if (error) {
        throw new Error(error.message || 'Could not unsubscribe.');
      }
    },

    async sendConfirmationEmail(email: string) {
      const confirmToken = createSignedToken(
        email,
        'confirm',
        config.tokenSecret
      );
      const unsubToken = createSignedToken(
        email,
        'unsubscribe',
        config.tokenSecret
      );
      const confirmUrl = `${config.appUrl}/api/confirm/?token=${encodeURIComponent(confirmToken)}`;
      const unsubscribeUrl = `${config.appUrl}/api/unsubscribe/?token=${encodeURIComponent(unsubToken)}`;

      const text = [
        'Confirm your V1 Report subscription',
        '',
        'You asked to get one email a month when the gauges update.',
        'Confirm by opening this link:',
        confirmUrl,
        '',
        'If you did not request this, ignore this email.',
        '',
        `Unsubscribe: ${unsubscribeUrl}`,
      ].join('\n');

      const html = `
        <div style="font-family: Quicksand, Helvetica, Arial, sans-serif; color: #111827; line-height: 1.5;">
          <p style="font-size: 16px; font-weight: 700;">Confirm your V1 Report subscription</p>
          <p>You asked to get one email a month when the gauges update.</p>
          <p><a href="${confirmUrl}" style="display:inline-block;background:#14b8a6;color:#0a0e1a;text-decoration:none;padding:10px 16px;border-radius:8px;font-weight:700;">Confirm subscription</a></p>
          <p style="font-size: 13px; color: #4b5563;">If you did not request this, ignore this email.</p>
          <p style="font-size: 12px; color: #6b7280;"><a href="${unsubscribeUrl}">Unsubscribe</a></p>
        </div>
      `.trim();

      const { error } = await resend.emails.send({
        from: config.fromEmail,
        to: email,
        subject: 'Confirm your V1 Report subscription',
        text,
        html,
        headers: unsubscribeHeaders(unsubscribeUrl),
      });
      if (error) {
        throw new Error(error.message || 'Could not send confirmation email.');
      }
    },
  };
}
