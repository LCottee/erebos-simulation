using NUnit.Framework;

namespace HiddenAgenda.Tests.EditMode
{
    public sealed class TimeFormatTests
    {
        [Test]
        public void FormatsGameMinutesAsHhmm()
        {
            Assert.That(TimeFormat.Hhmm(515), Is.EqualTo("08:35"));
        }
    }
}
