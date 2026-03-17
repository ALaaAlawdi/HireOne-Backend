from django.db.models.signals import post_save
from django.dispatch import receiver
from apps.profiles.models import UserDetails, UserPreferences
from .tasks import generate_rag_task

from apps.core.logger import setup_logger
logger = setup_logger(__name__)


@receiver(post_save, sender=UserDetails)
def create_rag_file(sender, instance, created, **kwargs):

    if created:
        return
         
    try:
        logger.info(f"Signal (UserDetails updated) triggered for user ID: {instance.user.id}")
        generate_rag_task.delay(instance.user.id)

    except Exception as e:
        logger.error(f"[RAG] Error for user {instance.user.id}: {str(e)}")
        raise Exception(f"[RAG] Error for user {instance.user.id}: {str(e)}")
        

@receiver(post_save, sender=UserPreferences)
def create_rag_file_on_preferences_update(sender, instance, created, **kwargs):
    try:

        if created:
            logger.info(f"Signal (UserPreferences saved) triggered for user ID: {instance.user.id}. Created: {created}")
            generate_rag_task.delay(instance.user.id)
            return
    
    except Exception as e:
        logger.error(f"[RAG] Error for user {instance.user.id}: {str(e)}")
        raise Exception(f"[RAG] Error for user {instance.user.id}: {str(e)}")
  

