namespace HiddenAgenda
{
    public static class TimeFormat
    {
        public static string Hhmm(int minutes)
        {
            var hours = minutes / 60 % 24;
            var remainingMinutes = minutes % 60;
            return $"{hours:00}:{remainingMinutes:00}";
        }
    }
}
