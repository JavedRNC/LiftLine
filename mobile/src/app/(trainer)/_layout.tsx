import { RoleTabs } from '@/components/tabs';
import { useI18n } from '@/lib/i18n';

export default function TrainerLayout() {
  const { t } = useI18n();
  return (
    <RoleTabs
      roles={['trainer']}
      tabs={[
        { name: 'trainees', title: t('myMembers'), icon: 'people' },
        { name: 'teaching', title: t('classes'), icon: 'calendar' },
        { name: 'account', title: t('profile'), icon: 'person' },
      ]}
    />
  );
}
