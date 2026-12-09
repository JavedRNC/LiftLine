import { RoleTabs } from '@/components/tabs';
import { useI18n } from '@/lib/i18n';

export default function StaffLayout() {
  const { t } = useI18n();
  return (
    <RoleTabs
      roles={['owner', 'manager', 'front_desk']}
      tabs={[
        { name: 'dashboard', title: t('dashboard'), icon: 'view-dashboard' },
        { name: 'members', title: t('members'), icon: 'account-group' },
        { name: 'checkin', title: t('checkIn'), icon: 'qrcode-scan' },
        { name: 'reminders', title: t('reminders'), icon: 'whatsapp' },
        { name: 'more', title: t('more'), icon: 'dots-horizontal-circle' },
      ]}
    />
  );
}
