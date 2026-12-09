import { RoleTabs } from '@/components/tabs';
import { useI18n } from '@/lib/i18n';

export default function MemberLayout() {
  const { t } = useI18n();
  return (
    <RoleTabs
      roles={['member']}
      tabs={[
        { name: 'home', title: t('home'), icon: 'home-variant' },
        { name: 'book', title: t('classes'), icon: 'calendar-month' },
        { name: 'programs', title: t('plans'), icon: 'dumbbell' },
        { name: 'progress', title: t('progress'), icon: 'chart-line' },
        { name: 'me', title: t('profile'), icon: 'account-circle' },
      ]}
    />
  );
}
